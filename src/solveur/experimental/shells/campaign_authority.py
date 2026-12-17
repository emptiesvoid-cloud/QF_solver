"""Owner-pinned M2-J registry consumption; this module never issues attestations."""
from __future__ import annotations

import base64
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
from types import MappingProxyType

from .catalog import ExperimentalShellError
from .contracts import DirectorBinding, Scope
from .mitc4d.directors import ApprovedInput

# An Owner-approved registry digest and its identifiable approval receipt must
# be installed here in a reviewed future release. No production trust exists yet.
APPROVED_REGISTRIES = MappingProxyType({})


def _unique(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError('Duplicate registry key')
        out[key] = value
    return out


def load_campaign_authority(model, path, attestation_id):
    """Consume a pinned, independently produced registry entry for one model.

    This is a local trust policy, not a cryptographic signature or a security
    boundary against a person able to alter the installed Python process.
    """
    from .assembly import SourceAuthority

    @dataclass(frozen=True)
    class CampaignSourceAuthority(SourceAuthority):
        registry_sha256: str
        attestation_id: str
        owner_approval: str

        def verify(self, actual):
            record = super().verify(actual)
            record["campaign_authority"] = {
                "campaign": "M2-J", "issuer": "M2-I1-BIS-D",
                "registry_sha256": self.registry_sha256,
                "attestation_id": self.attestation_id,
                "owner_approval": self.owner_approval,
            }
            return record

    try:
        if not isinstance(attestation_id, str) or not attestation_id:
            raise ValueError('An explicit attestation id is required')
        raw = Path(path).read_bytes()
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
                    'local_nodes', 'origin', 'authority_sha256', 'checks', 'provenance'}
        if set(entry) != required or entry['variant'] not in ('N', 'D'):
            raise ValueError('Incomplete attestation')
        if (model.request.selection.plate or entry['variant'] != model.request.selection.stabilization
                or entry['semantic_sha256'] != model.semantic_sha256):
            raise ValueError('Attestation does not cover this model and variant')
        if (type(entry['checks']) is not list or not entry['checks']
                or any(not isinstance(x, str) or not x for x in entry['checks'])
                or not isinstance(entry['provenance'], str) or not entry['provenance']):
            raise ValueError('Independent checks or provenance missing')
        scope = Scope(model.request.selection, entry['semantic_sha256'], entry['kernel_revision'],
                      entry['storage_revision'], entry['recovery_revision'], entry['domain_revision'])
        binding = DirectorBinding(**entry['binding'])
        source = base64.b64decode(entry['source_record_b64'], validate=True)
        local = tuple(tuple(row) for row in entry['local_nodes'])
        origin = tuple(entry['origin'])
        authority = CampaignSourceAuthority(ApprovedInput(scope, binding, source, local, origin), entry['authority_sha256'], digest, attestation_id, approval)
        authority.verify(model)
        authority.approved.incidences(model)
        return authority
    except (OSError, ValueError, TypeError, KeyError, UnicodeError) as exc:
        raise ExperimentalShellError('CAMPAIGN_ATTESTATION_REFUSED', '$.authority', str(exc), stage='preflight') from exc
