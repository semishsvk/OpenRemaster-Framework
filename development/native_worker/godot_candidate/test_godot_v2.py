"""V2 recipe regressions: named outputs/branding, with no real engine launch."""
import copy,hashlib,json,sys
from pathlib import Path
from types import SimpleNamespace
import pytest
import godot_build as g
from godot_export_child import output_path
from test_godot_build import plan
@pytest.fixture
def v2(plan):
 plan.update(schema='OpenRemaster.GodotDevBuildPlan.v2',output_name='OpenAzrael-0.1.0-dev.exe',console_wrapper=True,resource_metadata=True,sidecar_pck=True)
 source=Path(plan['source_root']);preset=source/'export_presets.cfg'
 text=preset.read_text(encoding='utf-8').replace('application/modify_resources=false','application/modify_resources=true').replace('binary_format/embed_pck=true','binary_format/embed_pck=false')+'debug/export_console_wrapper=1\n'
 preset.write_text(text,encoding='utf-8')
 for row in plan['source_files']:
  p=source/row['path'];row.update(sha256=g.sha(p),bytes=p.stat().st_size)
 console=source.parent/'windows_debug_x86_64_console.exe';console.write_bytes(b'UNIT_TEMPLATE_NOT_EXECUTABLE')
 plan['templates'].append(dict(path=str(console),sha256=g.sha(console)))
 return plan
def test_v2_plan_and_named_child_output(v2,tmp_path):
 assert len(g.validate_plan(v2))==64;g.verify_sources(v2)
 assert output_path(tmp_path,v2)==tmp_path/'export/OpenAzrael-0.1.0-dev.exe'
@pytest.mark.parametrize('name',['../escape.exe','C:/escape.exe','x\\y.exe','--flag.exe','game.console.exe','NUL.exe','name.exe:ADS','a.exe/other'])
def test_named_output_cannot_escape_or_become_a_command(v2,name):
 v2['output_name']=name
 with pytest.raises(g.GodotHold):g.validate_plan(v2)
@pytest.mark.parametrize('key,value',[('console_wrapper',1),('resource_metadata','true'),('sidecar_pck',None)])
def test_recipe_flags_require_exact_booleans(v2,key,value):
 v2[key]=value
 with pytest.raises(g.GodotHold,match='OUTPUT_POLICY_BOOLEAN'):g.validate_plan(v2)
def test_console_template_must_be_pinned(v2):
 v2['templates']=v2['templates'][:1]
 with pytest.raises(g.GodotHold,match='CONSOLE_TEMPLATE_PIN_REQUIRED'):g.validate_plan(v2)
def test_v1_does_not_silently_inherit_v2_policy(v2):
 v2['schema']='OpenRemaster.GodotDevBuildPlan.v1'
 with pytest.raises(g.GodotHold,match='PLAN_SCHEMA'):g.validate_plan(v2)
def artifacts(tmp_path,plan):
 out=tmp_path/'export';out.mkdir();name=plan['output_name'];stem=name[:-4]
 for name,data in ((name,b'MZ_UNIT'),(stem+'.console.exe',b'MZ_UNIT_CONSOLE'),(stem+'.pck',b'GDPC_UNIT')):(out/name).write_bytes(data)
 return out
def test_three_named_outputs_are_all_recorded(v2,tmp_path):
 artifacts(tmp_path,v2);rows=g.artifact_records(tmp_path,v2)
 assert len(rows)==3 and {x['path'] for x in rows}=={'export/OpenAzrael-0.1.0-dev.exe','export/OpenAzrael-0.1.0-dev.console.exe','export/OpenAzrael-0.1.0-dev.pck'}
def test_unregistered_output_is_rejected(v2,tmp_path):
 out=artifacts(tmp_path,v2);(out/'unexpected.dll').write_bytes(b'UNIT')
 with pytest.raises(g.GodotHold,match='ARTIFACT_NAMES'):g.artifact_records(tmp_path,v2)
def test_expected_console_output_cannot_be_omitted(v2,tmp_path):
 out=tmp_path/'export';out.mkdir();(out/v2['output_name']).write_bytes(b'MZ_UNIT');(out/'OpenAzrael-0.1.0-dev.pck').write_bytes(b'GDPC_UNIT')
 with pytest.raises(g.GodotHold,match='ARTIFACT_NAMES'):g.artifact_records(tmp_path,v2)
def modeled(v2,tmp_path,*,formatted=False):
 root=tmp_path/'worker';root.mkdir()
 raw=json.dumps(v2,indent=2).encode() if formatted else g.canonical(v2)
 (root/'GODOT-BUILD-PLAN.json').write_bytes(raw)
 (root/'TOOLS.json').write_text(json.dumps({'paths':{'python':sys.executable}}));(root/'SOURCE-INPUTS.json').write_text('{}')
 calls=[]
 class Owned:
  pid=456;returncode=0;tree_stopped=True
  def __init__(self,command,cwd,out,err,**kw):
   assert kw['headless'] is True;calls.append(command)
   stage=root/'state/operations'/('a'*32);dest=stage/'export';stem=v2['output_name'][:-4]
   for name,data in ((v2['output_name'],b'MZ_UNIT_MODEL'),(stem+'.console.exe',b'MZ_UNIT_CONSOLE'),(stem+'.pck',b'GDPC_UNIT')):(dest/name).write_bytes(data)
  def __enter__(self):return self
  def __exit__(self,*args):return None
  def poll(self):return 0
 admit=lambda *a:dict(operation_id='a'*32,project_id=v2['project_id'],plan_sha256=g.validate_plan(v2),development_execution_authorized=True,production_go=False,automatic_retry=False,evidence_reference='UNIT_DOUBLE_NOT_AUTHORITY')
 result=g.execute(root,'a'*32,{'godot_plan_sha256':hashlib.sha256(raw).hexdigest()},lambda *a:SimpleNamespace(AtomicProcess=Owned),admit=admit)
 return result,calls
@pytest.mark.parametrize('change',['missing','whitespace','different_plan'])
def test_formatted_plan_roundtrip_and_substitution(v2,tmp_path,change):
 result,calls=modeled(v2,tmp_path,formatted=True)
 def saved():
  return dict(operation_id='a'*32,worker=result,commit={'worker_result_sha256':hashlib.sha256(json.dumps(result,sort_keys=True).encode()).hexdigest()})
 stage=Path(result['stage'])
 original=stage/'godot-plan.original.json'
 assert original.read_bytes()==json.dumps(v2,indent=2).encode()
 assert (stage/'godot-plan.json').read_bytes()==g.canonical(v2)
 assert g.verify_saved(saved())['worker']==result
 if change=='missing':original.unlink()
 elif change=='whitespace':original.write_bytes(original.read_bytes()+b' ')
 else:
  original.write_bytes(g.canonical(dict(v2,timeout_seconds=123)))
  result['build_plan_sha256']=g.sha(original)
 with pytest.raises(g.GodotHold,match='SAVED_GODOT_PLAN_BINDING_CHANGED'):g.verify_saved(saved())
 assert len(calls)==1

def test_model_preserves_original_metadata_and_named_artifact_evidence(v2,tmp_path):
 preset=Path(v2['source_root'])/'export_presets.cfg';before=preset.read_bytes()
 result,calls=modeled(v2,tmp_path)
 assert preset.read_bytes()==before and b'application/modify_resources=true' in before
 assert len(result['artifacts']['files'])==3 and calls[0][-1].endswith('OpenAzrael-0.1.0-dev.exe')
 saved=dict(operation_id='a'*32,worker=result,commit={'worker_result_sha256':hashlib.sha256(json.dumps(result,sort_keys=True).encode()).hexdigest()})
 assert g.verify_saved(saved) is saved
@pytest.mark.parametrize('field,value,replace_manifest,reason',[
 ('completion_admission_evidence','OTHER',False,'SAVED_ARTIFACT_MANIFEST_BINDING'),
 ('gui_executed',True,True,'SAVED_GODOT_SCOPE'),
 ('signing_requested',True,True,'SAVED_GODOT_SCOPE'),
])
def test_saved_result_matches_export_manifest_and_scope(v2,tmp_path,field,value,replace_manifest,reason):
 result,_=modeled(v2,tmp_path)
 result['artifacts'][field]=value
 if replace_manifest:
  manifest=Path(result['stage'])/'artifacts.json'
  manifest.write_bytes(g.canonical(result['artifacts']))
  result['artifacts_manifest_sha256']=g.sha(manifest)
 saved=dict(operation_id='a'*32,worker=result,commit={'worker_result_sha256':hashlib.sha256(json.dumps(result,sort_keys=True).encode()).hexdigest()})
 with pytest.raises(g.GodotHold,match=reason):g.verify_saved(saved)

@pytest.mark.parametrize('name',['stdout','stderr'])
@pytest.mark.parametrize('change',['changed','missing','oversize'])
def test_saved_log_integrity(v2,tmp_path,name,change):
 result,calls=modeled(v2,tmp_path)
 saved=dict(operation_id='a'*32,worker=result,commit={'worker_result_sha256':hashlib.sha256(json.dumps(result,sort_keys=True).encode()).hexdigest()})
 log=Path(result['stage'])/(name+'.log')
 if change=='changed':
  log.write_bytes(b'changed')
  reason='SAVED_GODOT_LOG_CHANGED:'+name
 elif change=='missing':
  log.unlink()
  reason='SAVED_GODOT_LOG_UNAVAILABLE:'+name
 else:
  with log.open('wb') as stream:stream.truncate(64*1024*1024+1)
  reason='GODOT_LOG_LIMIT'
 with pytest.raises(g.GodotHold,match=reason):g.verify_saved(saved)
 assert len(calls)==1

def test_saved_worker_must_reference_frozen_plan(v2,tmp_path):
 result,_=modeled(v2,tmp_path)
 result['build_plan_sha256']='0'*64
 saved=dict(operation_id='a'*32,worker=result,commit={'worker_result_sha256':hashlib.sha256(json.dumps(result,sort_keys=True).encode()).hexdigest()})
 with pytest.raises(g.GodotHold,match='SAVED_GODOT_PLAN_BINDING_CHANGED'):g.verify_saved(saved)

def test_child_independently_rejects_device_output(v2,tmp_path):
 v2['output_name']='CON.exe'
 with pytest.raises(ValueError,match='OUTPUT_DEVICE_NAME'):output_path(tmp_path,v2)
def test_recipe_pck_mismatch_remains_fail_closed(v2,tmp_path):
 preset=Path(v2['source_root'])/'export_presets.cfg';preset.write_text(preset.read_text(encoding='utf-8').replace('binary_format/embed_pck=false','binary_format/embed_pck=true'),encoding='utf-8')
 for row in v2['source_files']:
  p=Path(v2['source_root'])/row['path'];row.update(sha256=g.sha(p),bytes=p.stat().st_size)
 with pytest.raises(g.GodotHold,match='PCK_POLICY_MISMATCH'):modeled(v2,tmp_path)

@pytest.mark.parametrize('case',['valid','changed','wrong_pin','signing'])
def test_read_only_preflight_cli(v2,tmp_path,case):
 import subprocess
 if case=='signing':
  preset=Path(v2['source_root'])/'export_presets.cfg'
  preset.write_bytes(preset.read_bytes().replace(b'codesign/enable=false',b'codesign/enable=true'))
  row=next(r for r in v2['source_files'] if r['path']==preset.name)
  row.update(bytes=preset.stat().st_size,sha256=g.sha(preset))
 root=tmp_path/'candidate';root.mkdir()
 recipe=root/'GODOT-BUILD-PLAN.json';recipe.write_text(json.dumps(v2,indent=2))
 pin='0'*64 if case=='wrong_pin' else g.sha(recipe)
 if case=='changed':(Path(v2['source_root'])/'project.godot').write_bytes(b'drift')
 result=subprocess.run([sys.executable,'-I','-S','-B',g.__file__,'--check-inputs',str(root),'--plan-sha256',pin],
                       capture_output=True,text=True,timeout=10)
 report=json.loads(result.stdout)
 assert list(root.iterdir())==[recipe]
 assert not result.stderr
 if case=='valid':
  assert result.returncode==0 and report['status']=='INPUTS_VERIFIED_ONLY'
  assert report['canonical_sha256']==g.validate_plan(v2) and report['input_sha256']==pin
  assert report['may_dispatch'] is report['production_go'] is report['export_executed'] is False
 else:
  assert result.returncode==2 and report['status']=='HOLD'
  assert report['reason']=={'changed':'SOURCE_CHANGED','wrong_pin':'COMMISSIONED_PLAN_PIN_REQUIRED','signing':'SIGNING_FORBIDDEN'}[case]
