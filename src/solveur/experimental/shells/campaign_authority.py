"""Owner-pinned M2-J registry consumption; this module never issues attestations."""
from __future__ import annotations

import base64
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
from types import MappingProxyType

from .catalog import ExperimentalShellError
from .contracts import DirectorBinding, Scope
from .mitc4d.directors import ApprovedInput

# Exact bytes independently reviewed and approved by the Owner for M2-J only.
APPROVED_REGISTRIES = MappingProxyType({
    '03d7f91555341b1e9306f354a862f7fa5c215a61e17cc6d9ee237a788875514b':
        'QF-030-M2-I6-P01-N-OWNER-20261217-001',
    '203d1575ae290ba5271825fbedb026d3022c6fe8ecb5220be1ace8585c0ab03e':
        'QF-030-M2-I6-MITC4D-COLLECTIVE-OWNER-20261217-001',
})


@dataclass(frozen=True)
class CampaignApprovedInput(ApprovedInput):
    """Physical input and the exact approved registry bytes that authorized it."""
    registry_bytes: bytes
    attestation_id: str


def _unique(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError('Duplicate registry key')
        out[key] = value
    return out


def _from_bytes(model, raw, attestation_id):
    from .assembly import SourceAuthority, STORAGE
    from . import mitc4d

    @dataclass(frozen=True)
    class CampaignSourceAuthority(SourceAuthority):
        registry_sha256: str
        attestation_id: str
        owner_approval: str

        def verify(self, actual):
            record = super().verify(actual)
            record['campaign_authority'] = {'campaign':'M2-J', 'issuer':'M2-I1-BIS-D',
                'registry_sha256':self.registry_sha256, 'attestation_id':self.attestation_id,
                'owner_approval':self.owner_approval}
            return record

    if not isinstance(raw, bytes) or not isinstance(attestation_id, str) or not attestation_id:
        raise ValueError('Explicit registry bytes and attestation id required')
    digest = hashlib.sha256(raw).hexdigest()
    approval = APPROVED_REGISTRIES.get(digest)
    if not isinstance(approval, str) or not approval:
        raise ValueError('Registry is not Owner approved')
    doc = json.loads(raw.decode('utf-8'), object_pairs_hook=_unique)
    if set(doc) != {'schema', 'campaign', 'issuer', 'owner_approval', 'entries'}:
        raise ValueError('Registry envelope mismatch')
    if (doc['schema'] != 'qf.m2j.director-registry/1' or doc['campaign'] != 'M2-J'
            or doc['issuer'] != 'M2-I1-BIS-D' or doc['owner_approval'] != approval
            or type(doc['entries']) is not list):
        raise ValueError('Unrecognized issuer, scope or Owner approval')
    ids = [e.get('id') for e in doc['entries'] if type(e) is dict]
    if len(ids) != len(doc['entries']) or len(ids) != len(set(ids)):
        raise ValueError('Ambiguous registry entries')
    entries = [e for e in doc['entries'] if e['id'] == attestation_id]
    if len(entries) != 1:
        raise ValueError('Attestation id absent')
    entry = entries[0]
    required = {'id', 'variant', 'semantic_sha256', 'kernel_revision', 'storage_revision',
                'recovery_revision', 'domain_revision', 'binding', 'source_record_b64',
                'local_nodes', 'origin', 'authority_sha256', 'checks', 'provenance', 'producer_evidence'}
    if set(entry) != required or entry['variant'] not in ('N', 'D'):
        raise ValueError('Incomplete attestation')
    if (model.request.selection.plate or entry['variant'] != model.request.selection.stabilization
            or entry['semantic_sha256'] != model.semantic_sha256):
        raise ValueError('Attestation does not cover this model and variant')
    if (entry['kernel_revision'] != mitc4d.KERNEL_REVISION or entry['storage_revision'] != STORAGE
            or entry['recovery_revision'] != mitc4d.RECOVERY_REVISION):
        raise ValueError('Installed kernel, storage or recovery revision mismatch')
    evidence = entry['producer_evidence']
    if (type(entry['checks']) is not list or not entry['checks']
            or any(not isinstance(x, str) or not x for x in entry['checks'])
            or not isinstance(entry['provenance'], str) or not entry['provenance']
            or type(evidence) is not list or not evidence
            or any(type(x) is not dict or set(x) != {'description', 'sha256'}
                   or not isinstance(x['description'], str) or not x['description']
                   or not isinstance(x['sha256'], str) or not re.fullmatch('[0-9a-f]{64}', x['sha256'])
                   for x in evidence)):
        raise ValueError('Independent checks, producer evidence or provenance missing')
    scope = Scope(model.request.selection, entry['semantic_sha256'], entry['kernel_revision'],
                  entry['storage_revision'], entry['recovery_revision'], entry['domain_revision'])
    binding = DirectorBinding(**entry['binding'])
    source = base64.b64decode(entry['source_record_b64'], validate=True)
    local = tuple(tuple(row) for row in entry['local_nodes'])
    origin = tuple(entry['origin'])
    approved = CampaignApprovedInput(scope, binding, source, local, origin, raw, attestation_id)
    authority = CampaignSourceAuthority(approved, entry['authority_sha256'], digest, attestation_id, approval)
    authority.verify(model)
    approved.incidences(model)
    return authority


def load_campaign_authority(model, path, attestation_id):
    """Consume a pinned independently produced registry entry for one model.

    This is local trust policy, not a signature or a security boundary against
    someone who can modify the installed Python process.
    """
    try:
        return _from_bytes(model, Path(path).read_bytes(), attestation_id)
    except (OSError, ValueError, TypeError, KeyError, UnicodeError) as exc:
        raise ExperimentalShellError('CAMPAIGN_ATTESTATION_REFUSED', '$.authority', str(exc), stage='preflight') from exc


def require_campaign_input(model, approved):
    """Enforce the pin at shared native consumers before any contribution."""
    try:
        if type(approved) is not CampaignApprovedInput:
            raise ValueError('Independently approved campaign input required')
        checked = _from_bytes(model, approved.registry_bytes, approved.attestation_id)
        if checked.approved != approved:
            raise ValueError('Campaign input differs from approved registry')
        return checked.verify(model)
    except (OSError, ValueError, TypeError, KeyError, UnicodeError) as exc:
        raise ExperimentalShellError('CAMPAIGN_ATTESTATION_REFUSED', '$.authority', str(exc), stage='preflight') from exc
