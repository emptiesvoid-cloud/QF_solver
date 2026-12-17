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
             'checks':['synthetic only'], 'provenance':'synthetic fixture, not an actual D visa',
             'producer_evidence':[{'description':'synthetic source fixture only','sha256':'1'*64}]}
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


@pytest.mark.parametrize('case', ('unknown_registry','model','variant','binding','source','chart','provenance','n03','id','kernel_revision','recovery_revision','producer_evidence'))
def test_campaign_registry_refuses_mismatch_before_assembly(tmp_path, monkeypatch, case):
    from solveur.experimental.shells import assembly
    monkeypatch.setattr(assembly,'assemble',lambda *a,**k: pytest.fail('global assembly entered'))
    def mutate(e):
        if case=='variant': e['variant']='D'
        if case=='binding': e['binding']['atlas_sha256']='0'*64
        if case=='source': e['source_record_b64']=base64.b64encode(b'{}').decode()
        if case=='chart': e['origin']=[1,0,0]
        if case=='provenance': e['provenance']=''
        if case=='kernel_revision': e['kernel_revision']='foreign/1'
        if case=='recovery_revision': e['recovery_revision']='foreign/1'
        if case=='producer_evidence': e['producer_evidence']=[]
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
    monkeypatch.setattr(NativeRun,'recover',lambda self,sites,**kwargs:sites)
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
    monkeypatch.setattr(exports,'native_export_bundle',lambda value,**kwargs:{'recovery.json':json.dumps(document).encode()})
    manifest=qf.save_experimental_result(result,tmp_path/'out',format='json',campaign_registry=path,attestation_id='synthetic-1')
    assert manifest['campaign_authority']['registry_sha256'] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert manifest['campaign_authority']['attestation_id'] == 'synthetic-1'
    assert manifest['campaign_authority']['owner_approval'] == 'synthetic approval only'


def test_native_consumers_refuse_untrusted_authority_before_contribution(monkeypatch):
    from solveur.experimental.shells import assembly, mitc4d
    model, authority=shell('N')
    monkeypatch.setattr(assembly, 'EvidenceStore', lambda *a,**k: pytest.fail('store created before authority check'))
    with pytest.raises(qf.ExperimentalShellError, match='CAMPAIGN_ATTESTATION_REFUSED'):
        assembly.assemble(model,authority=authority,original=None)
    kernel=mitc4d.MITC4DKernel(authority.approved, lambda *a: pytest.fail('emitted before authority check'), object())
    with pytest.raises(qf.ExperimentalShellError, match='CAMPAIGN_ATTESTATION_REFUSED'):
        kernel.plan(model)


def test_direct_native_recovery_refuses_adverse_and_unapproved(monkeypatch):
    from solveur.experimental.shells import recovery
    from test_m2_i6_bis_public_results import fake_run
    model,_=shell('N')
    with pytest.raises(ValueError,match='adverse'):
        recovery.recover_native(fake_run(monkeypatch,model,'FAIL'),[])
    with pytest.raises(qf.ExperimentalShellError,match='INDEPENDENT_ATTESTATION_REQUIRED'):
        recovery.recover_native(fake_run(monkeypatch,model,'PASS'),[])


@pytest.mark.parametrize('variant', ('N','D'))
def test_approved_registry_reaches_local_kernel_plan_without_global_assembly(tmp_path, monkeypatch, variant):
    from solveur.experimental.shells import assembly, mitc4d
    from solveur.experimental.shells.campaign_authority import load_campaign_authority
    model,path=registry(tmp_path,monkeypatch,variant)
    authority=load_campaign_authority(model,path,'synthetic-1')
    monkeypatch.setattr(assembly,'assemble',lambda *a,**k: pytest.fail('global assembly entered'))
    store=assembly.EvidenceStore(authority.approved.scope)
    kernel=mitc4d.MITC4DKernel(authority.approved,store.write,store)
    plan=kernel.plan(model)
    assert plan.scope.selection.stabilization == variant
    assert len(plan.cells) == len(model.request.elements)


def test_plain_authority_cannot_strip_campaign_provenance(tmp_path, monkeypatch):
    from solveur.experimental.shells import assembly
    from solveur.experimental.shells.campaign_authority import load_campaign_authority
    model,path=registry(tmp_path,monkeypatch)
    scoped=load_campaign_authority(model,path,'synthetic-1')
    plain=assembly.SourceAuthority(scoped.approved,scoped.expected_sha256)
    monkeypatch.setattr(assembly,'EvidenceStore',lambda *a,**k: pytest.fail('store created before authority check'))
    with pytest.raises(ValueError,match='Campaign authority record mismatch'):
        assembly.assemble(model,authority=plain,original=None)


def test_two_approved_registries_cannot_relabel_a_result(tmp_path, monkeypatch):
    from types import MappingProxyType, SimpleNamespace
    from solveur.experimental.shells.campaign_authority import load_campaign_authority
    from solveur.experimental.shells import campaign_authority
    from solveur.experimental.shells.results import NativeRun
    from test_m2_i6_bis_public_results import fake_run
    first=tmp_path/'a'; second=tmp_path/'b'; first.mkdir(); second.mkdir()
    model,a=registry(first,monkeypatch)
    _,b=registry(second,monkeypatch,mutate=lambda e:e.update(provenance='another synthetic review'))
    pins={hashlib.sha256(a.read_bytes()).hexdigest():'synthetic approval only',
          hashlib.sha256(b.read_bytes()).hexdigest():'synthetic approval only'}
    monkeypatch.setattr(campaign_authority,'APPROVED_REGISTRIES',MappingProxyType(pins))
    authority=load_campaign_authority(model,a,'synthetic-1')
    run=fake_run(monkeypatch,model); store=run.solution.reduction.assembly.store
    ref=SimpleNamespace(role='authority'); store.inventory=lambda:(ref,); store.json=lambda _:authority.verify(model)
    monkeypatch.setattr(NativeRun,'recover',lambda self,sites,**kwargs:sites)
    assert qf.recover_experimental_shell(run,mode='ELEMENT_CENTER',campaign_registry=a,attestation_id='synthetic-1')
    with pytest.raises(qf.ExperimentalShellError,match='CAMPAIGN_ATTESTATION_REFUSED'):
        qf.recover_experimental_shell(run,mode='ELEMENT_CENTER',campaign_registry=b,attestation_id='synthetic-1')


def test_registry_changed_between_validation_and_export_is_refused(tmp_path, monkeypatch):
    from types import MappingProxyType, SimpleNamespace
    from solveur.experimental.shells import campaign_authority, exports, recovery
    from test_m2_i6_bis_public_results import fake_run
    a_dir=tmp_path/'a'; b_dir=tmp_path/'b'; a_dir.mkdir(); b_dir.mkdir()
    model,a=registry(a_dir,monkeypatch)
    _,b=registry(b_dir,monkeypatch,mutate=lambda e:e.update(provenance='other synthetic source'))
    raw_a,raw_b=a.read_bytes(),b.read_bytes()
    monkeypatch.setattr(campaign_authority,'APPROVED_REGISTRIES',MappingProxyType({
        hashlib.sha256(raw_a).hexdigest():'synthetic approval only',hashlib.sha256(raw_b).hexdigest():'synthetic approval only'}))
    authority=campaign_authority.load_campaign_authority(model,a,'synthetic-1')
    run=fake_run(monkeypatch,model); store=run.solution.reduction.assembly.store
    ref=SimpleNamespace(role='authority'); store.inventory=lambda:(ref,); store.json=lambda _:authority.verify(model)
    recovered=object.__new__(recovery.RecoveredNativeRun); object.__setattr__(recovered,'source',run)
    monkeypatch.setattr(recovery.RecoveredNativeRun,'verify',lambda self:None)
    monkeypatch.setattr(exports,'native_export_bundle',lambda _,**kwargs: {'recovery.json':b'{}'})
    original_read=type(a).read_bytes; calls=[]
    def switched(path):
        if path==a:
            calls.append(1)
            return raw_a if len(calls)==1 else raw_b
        return original_read(path)
    monkeypatch.setattr(type(a),'read_bytes',switched)
    with pytest.raises(qf.ExperimentalShellError,match='CAMPAIGN_ATTESTATION_REFUSED'):
        qf.save_experimental_result(recovered,tmp_path/'out',format='json',campaign_registry=a,attestation_id='synthetic-1')
    assert not (tmp_path/'out').exists() and len(calls)==2


def test_two_entries_cannot_relabel_a_result(tmp_path, monkeypatch):
    from types import MappingProxyType, SimpleNamespace
    from solveur.experimental.shells import campaign_authority
    from solveur.experimental.shells.results import NativeRun
    from test_m2_i6_bis_public_results import fake_run
    model,path=registry(tmp_path,monkeypatch)
    doc=json.loads(path.read_bytes()); entry=dict(doc['entries'][0]); entry['id']='synthetic-2'; doc['entries'].append(entry)
    raw=json.dumps(doc).encode(); path.write_bytes(raw)
    monkeypatch.setattr(campaign_authority,'APPROVED_REGISTRIES',MappingProxyType({hashlib.sha256(raw).hexdigest():'synthetic approval only'}))
    authority=campaign_authority.load_campaign_authority(model,path,'synthetic-1')
    run=fake_run(monkeypatch,model); store=run.solution.reduction.assembly.store
    ref=SimpleNamespace(role='authority'); store.inventory=lambda:(ref,); store.json=lambda _:authority.verify(model)
    monkeypatch.setattr(NativeRun,'recover',lambda self,sites,**kwargs:sites)
    with pytest.raises(qf.ExperimentalShellError,match='CAMPAIGN_ATTESTATION_REFUSED'):
        qf.recover_experimental_shell(run,mode='ELEMENT_CENTER',campaign_registry=path,attestation_id='synthetic-2')


def test_real_evidence_store_seals_campaign_authority(tmp_path, monkeypatch):
    from dataclasses import asdict
    from solveur.experimental.shells import assembly
    from solveur.experimental.shells.campaign_authority import load_campaign_authority
    model,path=registry(tmp_path,monkeypatch)
    authority=load_campaign_authority(model,path,'synthetic-1')
    store=assembly.EvidenceStore(authority.approved.scope)
    authority_ref=store.record('authority',authority.verify(model))
    inventory=store.record('producer/inventory',[asdict(ref) for ref in store.staged()])
    store.commit()
    recorded=store.json(inventory)
    assert len(recorded)==1 and recorded[0]['sha256']==authority_ref.sha256
    assert store.json(authority_ref)['campaign_authority']['registry_sha256']==hashlib.sha256(path.read_bytes()).hexdigest()
    store._data[authority_ref]=b'{}'
    with pytest.raises(ValueError,match='digest mismatch'):
        store.bytes(authority_ref)


def test_archived_result_chain_rejects_adverse_or_unbound_lifted_bytes():
    from dataclasses import replace
    from solveur.experimental.shells.recovery import _verify_archive_chain
    from solveur.experimental.shells.recovery_archive import ArchivedState
    from solveur.experimental.shells.model_io import _canonical
    payloads={}; refs={}
    def add(role,data):
        raw=data if isinstance(data,bytes) else _canonical(data)
        ref={'role':role,'sha256':hashlib.sha256(raw).hexdigest(),'shape':[],
             'representation':'i4/json' if not isinstance(data,bytes) else 'source-bytes','unit':'1','frame':'global'}
        refs[role]=ref; payloads[ref['sha256']]=raw; return ref
    lifted=add('lifted_solution',b'actual-lifted-bytes')
    authority=add('authority',{'synthetic':'only'})
    source=add('director_source',b'synthetic producer source')
    chart=add('chart',{'synthetic':'chart'})
    inventory=add('producer/inventory',[authority,source,chart])
    assembly={'refs':[inventory]}; a=add('assembly',assembly)
    reduction_refs=[add('reduction-'+str(i),b'reduction-'+bytes([i])) for i in range(7)]+[None]
    reduction=add('reduction',{'assembly':a,'operands':reduction_refs})
    options=add('engine/options',{'engine':'scipy._superlu.gstrf','nrhs':1})
    component=add('engine-matrix/data',b'synthetic sparse data')
    matrix=add('engine-matrix',{'data':component})
    rhs=add('engine/rhs',b'rhs'); raw_solution=add('engine/z',b'z')
    factors=[add(role,{'test':role}) for role in ('engine/quality','engine/L','engine/U','engine/perm_r','engine/perm_c','engine/pivots')]
    trace={'raw':chart,'stored':chart,'load':source,'reduced':reduction_refs[0],
           'reduced_load':reduction_refs[1],'scaling':reduction_refs[4],
           'engine_matrix':matrix,'engine_rhs':rhs,'engine_options':options,
           'raw_solution':raw_solution,'lifted_solution':lifted,'factor_checks':factors}
    solution={'reduction':reduction,'trace':trace}; sol=add('solution',solution)
    proof=add('guard-proof',b'synthetic guard proof')
    checks=[{'check':'factorization','decision':'PASS','operands':[options,matrix,rhs,raw_solution,*factors]}]
    for name in ('engine','permuted','reduced','assembled','strain'):
        checks.append({'check':name,'decision':'PASS','operands':[proof,add('guard/'+name,b'proof-'+name.encode())]})
    checks.append({'check':'balance','decision':'PASS','operands':[add('mechanics',b'mechanics')]})
    result={'solution':sol,'decision':'PASS','checks':checks}; add('result',result)
    state=ArchivedState({'selection':{'formulation':'QF-MITC4D'}},result,solution,assembly,lifted,b'actual-lifted-bytes',refs,payloads)
    pin=refs['result']['sha256']
    _verify_archive_chain(state,result_sha256=pin)
    for damaged in (chart,proof,component):
        with pytest.raises(ValueError,match='digest mismatch'):
            _verify_archive_chain(replace(state,payloads={**payloads,damaged['sha256']:b'corrupt'}),result_sha256=pin)
    with pytest.raises(ValueError,match='pinned result'):
        _verify_archive_chain(state,result_sha256='0'*64)
    with pytest.raises(ValueError,match='Unbound archived reference|authority is not in'):
        _verify_archive_chain(replace(state,refs={**refs,'authority':{'role':'authority','sha256':'0'*64}}),result_sha256=pin)
    with pytest.raises(ValueError,match='lifted bytes'):
        _verify_archive_chain(replace(state,lifted_bytes=b'changed'),result_sha256=pin)
    with pytest.raises(ValueError,match='record differs'):
        _verify_archive_chain(replace(state,result={'solution':sol,'decision':'FAIL'}),result_sha256=pin)
    def change_result(result):
        ref={**refs['result'],'sha256':hashlib.sha256(_canonical(result)).hexdigest()}
        return replace(state,result=result,refs={**refs,'result':ref},payloads={**payloads,ref['sha256']:_canonical(result)}),ref['sha256']
    failing,failed_pin=change_result({'solution':sol,'decision':'FAIL','checks':checks})
    with pytest.raises(ValueError,match='adverse'):
        _verify_archive_chain(failing,result_sha256=failed_pin)
    incomplete,incomplete_pin=change_result({'solution':sol,'decision':'PASS','checks':checks[:-1]})
    with pytest.raises(ValueError,match='required passing checks'):
        _verify_archive_chain(incomplete,result_sha256=incomplete_pin)
    empty_checks=[{**c,'operands':[]} if c['check']=='factorization' else c for c in checks]
    empty,empty_pin=change_result({'solution':sol,'decision':'PASS','checks':empty_checks})
    with pytest.raises(ValueError,match='operand evidence'):
        _verify_archive_chain(empty,result_sha256=empty_pin)
    tuple_checks=[{**c,'operands':tuple(c['operands'])} if c['check']=='strain' else c for c in checks]
    same=replace(state,result={'solution':sol,'decision':'PASS','checks':tuple_checks},payloads={**payloads,proof['sha256']:b'corrupt'})
    with pytest.raises(ValueError,match='digest mismatch'):
        _verify_archive_chain(same,result_sha256=pin)


def test_derived_results_refuse_adverse_native_run(monkeypatch):
    from solveur.experimental.shells import exports, recovery
    from test_m2_i6_bis_public_results import fake_run
    from test_experimental_shell_native import plate
    run=fake_run(monkeypatch,plate(),'FAIL')
    with pytest.raises(qf.ExperimentalShellError,match='NUMERICAL_GUARD_REFUSED'):
        recovery.element_energies(run)
    recovered=object.__new__(recovery.RecoveredNativeRun); object.__setattr__(recovered,'source',run)
    monkeypatch.setattr(recovery.RecoveredNativeRun,'verify',lambda self:None)
    with pytest.raises(qf.ExperimentalShellError,match='NUMERICAL_GUARD_REFUSED'):
        recovery.nodal_averages(recovered)
    with pytest.raises(qf.ExperimentalShellError,match='NUMERICAL_GUARD_REFUSED'):
        exports.native_export_bundle(recovered)


def test_direct_hct_archive_rejects_changed_quadrature_weights(monkeypatch):
    from dataclasses import replace
    from solveur.experimental.shells import recovery, recovery_archive
    from solveur.experimental.shells.contracts import Site, OperandRef
    ref=OperandRef('synthetic','0'*64,(),'json/1','1','plate')
    site=Site(0,'INTEGRATION_POINT',12,(0.0,0.2,0.3,0.5),(0.2,0.3,0.0),ref,None,None,0.1,0.2)
    restored=object()
    monkeypatch.setattr(recovery_archive,'restore_native_run',lambda state,model:restored)
    monkeypatch.setattr(recovery,'hct3_integration_sites',lambda run,parent:(site,))
    recovery._verify_archived_hct_sites(object(),object(),(site,))
    with pytest.raises(ValueError,match='Unrecognized integration site'):
        recovery._verify_archived_hct_sites(object(),object(),(replace(site,weight_physical=0.4),))


def test_archived_native_guard_operands_match_verified_system(monkeypatch):
    from types import SimpleNamespace as NS
    from fractions import Fraction
    from solveur.experimental.shells import recovery, results
    model=NS(semantic_sha256='synthetic-model')
    ref=lambda name:NS(role=name)
    matrix,rhs,raw=ref('engine/B'),ref('engine/b'),ref('engine/z')
    kp,fp,permuted=ref('kp'),ref('fp'),ref('pi')
    kr,fr,free=ref('kr'),ref('fr'),ref('free')
    stored,lifted,load,aseal,rseal=ref('stored'),ref('lifted'),ref('load'),ref('assembly'),ref('reduction')
    raw_matrix,scale=ref('raw'),ref('scale')
    trace=NS(engine_matrix=matrix,engine_rhs=rhs,raw_solution=raw,lifted_solution=lifted,
             raw=raw_matrix,stored=stored,load=load,reduced=kr,reduced_load=fr,scaling=scale)
    def read_record(ref):
        return {'metrics':{'status':'PASS','gaps':{'test':0.0}}} if ref.role=='mechanics' else {'bounds':{'status':'PASS','lower':'0','upper':'0'}}
    assembly=NS(model=model,plate=None,raw=raw_matrix,stored=stored,load=load,seal=aseal,store=NS(json=read_record))
    reduction=NS(assembly=assembly,kp=kp,fp=fp,kr=kr,fr=fr,scale=scale,seal=rseal)
    solution=NS(reduction=reduction,trace=trace,permuted=permuted,free=free)
    def check(name,*operands): return NS(check=name,decision='PASS',operands=operands,lower=Fraction(0),upper=Fraction(0),limit=Fraction(1,100000000))
    factor=check('factorization',ref('factor'))
    checks=[factor,check('engine',matrix,rhs,raw,ref('guard/engine')),
            check('permuted',kp,fp,permuted,ref('guard/permuted')),
            check('reduced',kr,fr,free,ref('guard/reduced')),
            check('assembled',stored,lifted,load,rseal,ref('guard/assembled')),
            check('strain',aseal,lifted,load,ref('guard/strain')),
            check('balance',lifted,load,ref('reactions'),ref('mechanics'))]
    run=object.__new__(results.NativeRun)
    object.__setattr__(run,'solution',solution);object.__setattr__(run,'decision','PASS')
    object.__setattr__(run,'seal',NS(sha256='trusted'))
    object.__setattr__(run,'result',NS(checks=tuple(checks)))
    monkeypatch.setattr(results.NativeRun,'verify',lambda self:None)
    monkeypatch.setattr(results,'_factor_check',lambda actual:factor)
    assert recovery._verified_archive_run(object(),model,'trusted',existing=run) is run
    trace.raw=ref('wrong-raw')
    with pytest.raises(ValueError,match='trace differs'):
        recovery._verified_archive_run(object(),model,'trusted',existing=run)
    trace.raw=raw_matrix
    assembly.store.json=lambda item: {'metrics':{'status':'PASS','gaps':{'test':0.0}}} if item.role=='mechanics' else {'bounds':{'status':'PASS','lower':'1','upper':'1'}}
    with pytest.raises(ValueError,match='guard bounds differ'):
        recovery._verified_archive_run(object(),model,'trusted',existing=run)
    assembly.store.json=read_record
    checks[1]=check('engine',matrix,rhs,raw,ref('guard/engine'))
    checks[1].lower=checks[1].upper=Fraction(1)
    object.__setattr__(run,'result',NS(checks=tuple(checks)))
    assembly.store.json=lambda item: {'metrics':{'status':'PASS','gaps':{'test':0.0}}} if item.role=='mechanics' else {'bounds':{'status':'PASS','lower':'1','upper':'1'}}
    with pytest.raises(ValueError,match='guard bounds differ'):
        recovery._verified_archive_run(object(),model,'trusted',existing=run)
    assembly.store.json=read_record
    checks[1]=check('engine',ref('wrong'),rhs,raw,ref('guard/engine'))
    object.__setattr__(run,'result',NS(checks=tuple(checks)))
    with pytest.raises(ValueError,match='guard operands differ'):
        recovery._verified_archive_run(object(),model,'trusted',existing=run)
