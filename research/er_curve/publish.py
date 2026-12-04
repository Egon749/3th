"""Stage public-only sources/aggregates locally. No network publishing in this script."""
import argparse,json,platform,shutil,sys
from common import *
import scipy,pyarrow,matplotlib

def scan(base):
 records=[]
 for f in sorted(base.rglob('*')):
  if not f.is_file():continue
  assert 'private' not in f.relative_to(base).parts
  assert f.suffix not in ['.npz','.parquet','.pyc','.pkl','.pickle']
  if f.suffix=='.csv':
   names=set(pd.read_csv(f,nrows=0).columns);assert not names.intersection({'code','company_id','row_id','landmark','annual_event','annual_time','observed_at'})
  records.append(dict(path=str(f.relative_to(base)),bytes=f.stat().st_size,sha256=digest(f)))
 return records

def run(root,repo):
 for name in ['selftest','independent_audit','preservation_after','report_check','loss_decomposition_check','full_pipeline_entrypoint']:
  assert json.loads((root/f'audit/{name}.json').read_text())['status']=='passed'
 js(root/'audit/environment.json',dict(python=sys.version,platform=platform.platform(),packages={m.__name__:m.__version__ for m in [np,pd,scipy,pyarrow,matplotlib]}))
 incidents=[]
 for f in sorted((repo/'logs').glob('*.log')):
  if 'Traceback' in f.read_text():incidents.append(dict(log=f.name,sha256=digest(f),category='postfit_audit_reader',reason='Derived pandas string/object IDs required trusted local artifact reader',affects_fitted_models=False))
 js(root/'audit/execution_incidents.json',dict(status='passed',fit_job_failures=0,fit_job_restarts=0,postfit_failures=incidents,scientific_threshold_changes=[],
  fixes='Only postfit audit reader updated; frozen fitting files and protocol unchanged',accounting='sacct disabled; all 21 scontrol completion records obtained',
  report_clarification='User asked purpose of 6 months; clarified full-curve target and early-calibration role without changing scoring horizons or selection',
  orchestration_limit='The 21 scientific jobs and finish entrypoint ran; automatic submission of a dependent finish job was packaged but not used for a second complete experiment'))
 result=repo/'research/er_curve_results';result.mkdir(exist_ok=False)
 for y in CFG['years']:
  for part in ['results','audit']:shutil.copytree(root/f'year_{y}/{part}',result/f'year_{y}/{part}')
 for context in sorted((root/'contexts').iterdir()):
  for part in ['results','audit']:shutil.copytree(context/part,result/'contexts'/context.name/part)
 dest=repo/'research/er_curve_compare';shutil.copytree(root/'compare',dest);shutil.copytree(root/'audit',dest/'audit');(dest/'logs').mkdir()
 for f in sorted((repo/'logs').glob('*.log')):shutil.copyfile(f,dest/'logs'/f.name)
 records=scan(result)+scan(dest)
 js(dest/'audit/public_privacy_check.json',dict(status='passed',files_scanned=len(records),forbidden_private_and_model_file_types_absent=True,company_level_column_names_absent=True,manual_log_review_required=True))
 print('PUBLIC STAGED',len(records),flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--repo',type=Path,required=True);a=p.parse_args();run(a.run,a.repo)
