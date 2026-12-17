"""Synthetic campaign trust witnesses; no D visa and no global FEM execution."""
import base64
from dataclasses import asdict
import hashlib
import json
from types import MappingProxyType

import pytest
import qf_solver as qf
from test_experimental_shell_native import shell, n03


def registry(tmp_path, monkeypatch, variant='N', mutate=None, pin=True):
    from solveur.experimental.shells import campaign_authority
    model, authority = shell(variant)
    a = authority.approved
    entry = {'id':'synthetic-1', 'variant':variant, 'semantic_sha256':a.scope.semantic_sha256,
             'kernel_revision':a.scope.kernel_revision, 'storage_revision':a.scope.storage_revision,
             'recovery_revision':a.scope.recovery_revision, 'domain_revision':a.scope.domain_revision,
             'binding':asdict(a.expected), 'source_record_b64':base64.b64encode(a.source_record).decode('ascii'),
             'local_nodes':a.local_nodes, 'origin':a.origin, 'authority_sha256':authority.expected_sha256,
             'checks':['synthetic only'], 'provenance':'synthetic fixture, not an actual D visa'}
    if mutate: mutate(entry)
    doc={'schema':'qf.m2j.director-registry/1','campaign':'M2-J','issuer':'M2-I1-BIS-D',
         'owner_approval':'synthetic approval only','entries':[entry]}
    data=json.dumps(doc,ensure_ascii=False).encode('utf-8'); p=tmp_path/'registry.json'; p.write_bytes(data)
    if pin:
        monkeypatch.setattr(campaign_authority,'APPROVED_REGISTRIES',MappingProxyType({hashlib.sha256(data).hexdigest():doc['owner_approval']}))
    return model,p


@pytest.mark.parametrize('variant', ('N','D'))
def test_campaign_registry_reaches_engine_boundary_without_global_assembly(tmp_path, monkeypatch, variant):
    from solveur.experimental.shells import assembly, constraints, solver
    model,path=registry(tmp_path,monkeypatch,variant)
    events=[]
    class ReachedEngine(Exception): pass
    class Store:
        def abort(self): events.append('abort')
    class Assembly: store=Store()
    native=Assembly()
    class Reduction:
        assembly=native
        decimal=False
        B=object(); b=object()
        def verify(self): events.append('reduction-verify')
    reduction=Reduction()
    def intercept(actual, *, authority, q12, original):
        assert actual is model and q12 is None and original is None
        record=authority.verify(model)
        assert record['campaign_authority']['registry_sha256'] == hashlib.sha256(path.read_bytes()).hexdigest()
        assert record['campaign_authority']['attestation_id'] == 'synthetic-1'
        events.append('assembly-double')
        return native
    def reduce(actual):
        assert actual is native; events.append('reduction-double'); return reduction
    def engine(store, matrix, rhs):
        assert store is native.store and matrix is reduction.B and rhs is reduction.b
        events.append('engine-boundary'); raise ReachedEngine
    monkeypatch.setattr(assembly,'assemble',intercept)
    monkeypatch.setattr(constraints,'reduce_system',reduce)
    monkeypatch.setattr(solver,'binary_engine',engine)
    with pytest.raises(ReachedEngine):
        qf.solve_experimental_model(model,allow_experimental=True,campaign_registry=path,attestation_id='synthetic-1')
    assert events == ['assembly-double','reduction-double','reduction-verify','engine-boundary','abort']


@pytest.mark.parametrize('case', ('unknown_registry','model','variant','binding','source','chart','provenance','n03','id'))
def test_campaign_registry_refuses_mismatch_before_assembly(tmp_path, monkeypatch, case):
    from solveur.experimental.shells import assembly
    monkeypatch.setattr(assembly,'assemble',lambda *a,**k: pytest.fail('global assembly entered'))
    def mutate(e):
        if case=='variant': e['variant']='D'
        if case=='binding': e['binding']['atlas_sha256']='0'*64
        if case=='source': e['source_record_b64']=base64.b64encode(b'{}').decode()
        if case=='chart': e['origin']=[1,0,0]
        if case=='provenance': e['provenance']=''
    model,path=registry(tmp_path,monkeypatch,mutate=mutate,pin=case!='unknown_registry')
    if case=='model':
        d=model.to_dict(); d['materials']['s']['E']*=0.9; model=qf.experimental_model_from_dict(d)
    if case=='n03': model=n03('N')
    with pytest.raises(qf.ExperimentalShellError):
        qf.solve_experimental_model(model,allow_experimental=True,campaign_registry=path,
                                    attestation_id='other' if case=='id' else 'synthetic-1')


def test_campaign_recovery_checks_sealed_authority(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from solveur.experimental.shells.results import NativeRun
    from test_m2_i6_bis_public_results import fake_run
    model,path=registry(tmp_path,monkeypatch)
    from solveur.experimental.shells.campaign_authority import load_campaign_authority
    authority=load_campaign_authority(model,path,'synthetic-1')
    run=fake_run(monkeypatch,model)
    assembly=run.solution.reduction.assembly
    reference=SimpleNamespace(role='authority')
    assembly.store.inventory=lambda:(reference,)
    assembly.store.json=lambda ref:authority.verify(model)
    monkeypatch.setattr(NativeRun,'recover',lambda self,sites:sites)
    assert qf.recover_experimental_shell(run,mode='ELEMENT_CENTER',parents=[0],
                campaign_registry=path,attestation_id='synthetic-1') == [(0,1),(0,3)]
    # Same native binding in a different approved registry must not relabel an old result.
    other_model,other_path=registry(tmp_path,monkeypatch,mutate=lambda e:e.update(provenance='other independently approved record'))
    assert other_model.semantic_sha256 == model.semantic_sha256
    with pytest.raises(qf.ExperimentalShellError,match='CAMPAIGN_ATTESTATION_REFUSED'):
        qf.recover_experimental_shell(run,mode='ELEMENT_CENTER',campaign_registry=other_path,attestation_id='synthetic-1')
    assembly.store.json=lambda ref:{'tampered':True}
    with pytest.raises(qf.ExperimentalShellError,match='CAMPAIGN_ATTESTATION_REFUSED'):
        qf.recover_experimental_shell(run,mode='ELEMENT_CENTER',campaign_registry=path,attestation_id='synthetic-1')


def test_campaign_export_records_sealed_registry_identity(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from solveur.experimental.shells import exports, recovery
    from solveur.experimental.shells.campaign_authority import load_campaign_authority
    from test_m2_i6_bis_public_results import fake_run
    model,path=registry(tmp_path,monkeypatch)
    authority=load_campaign_authority(model,path,'synthetic-1')
    run=fake_run(monkeypatch,model); assembly=run.solution.reduction.assembly
    reference=SimpleNamespace(role='authority')
    assembly.store.inventory=lambda:(reference,)
    assembly.store.json=lambda ref:authority.verify(model)
    result=object.__new__(recovery.RecoveredNativeRun)
    object.__setattr__(result,'source',run)
    monkeypatch.setattr(recovery.RecoveredNativeRun,'verify',lambda self:None)
    document={'model':model.to_dict(),'scope':{'semantic_sha256':model.semantic_sha256},'decision':'PASS','qualification':'NONE'}
    monkeypatch.setattr(exports,'native_export_bundle',lambda value:{'recovery.json':json.dumps(document).encode()})
    manifest=qf.save_experimental_result(result,tmp_path/'out',format='json',campaign_registry=path,attestation_id='synthetic-1')
    assert manifest['campaign_authority']['registry_sha256'] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert manifest['campaign_authority']['attestation_id'] == 'synthetic-1'
    assert manifest['campaign_authority']['owner_approval'] == 'synthetic approval only'
