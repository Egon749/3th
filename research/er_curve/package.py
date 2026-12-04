"""Build public ZIP and exercise its extracted selftest entrypoint."""
import argparse,json,os,subprocess,sys,tempfile,zipfile
from common import *

def run(repo):
 dest=repo/'research/er_curve_delivery';dest.mkdir(exist_ok=False)
 files=[]
 for name in ['er_curve','er_curve_results','er_curve_compare']:
  files += [f for f in (repo/'research'/name).rglob('*') if f.is_file() and '__pycache__' not in f.parts]
 files += list((repo/'research/er_safe/training').rglob('*.py'))
 files += [repo/'research/er_safe/mixture.py',repo/'research/code/core.py',repo/'research/vendor/exact_decomposition.py',repo/'research/vendor/frozen_scoring.py']
 files=sorted(set(files));manifest=[]
 for f in files:
  name=str(f.relative_to(repo));assert 'private' not in f.relative_to(repo).parts and f.suffix not in ['.npz','.parquet','.pyc','.pkl','.pickle']
  manifest.append(dict(path=name,bytes=f.stat().st_size,sha256=digest(f)))
 readme='''# FD-RSF 完整曲线ER验证公开复跑包

中文报告：research/er_curve_compare/execution_notes_zh.md
固定数学规则与依赖：research/er_curve/README_ZH.md、protocol.json、requirements.txt

解压后在包根目录独立复跑构造自检：

```bash
PY=python3 bash research/er_curve/reproduce.sh selftest --output /new/path/selftest.json
```

完整实证需要授权的Lemon私有输入与上一轮隔离森林；接口与Slurm入口见README。包中没有公司清单、风险集、模型、路由、逐周评分或私有预测，不能由公开汇总恢复这些数据。

模型预测完整支持曲线，6个月只是预定早期校准检查点。全部预定期限和不利结果均保留。r不是正确率，证据质量不是统计置信区间；历史数据的公司隔离不等于全开发流程从未暴露的前瞻验证。
'''
 target=dest/'FD_RSF_ER_Curve_Objective_V1_20261204.zip'
 def put(z,name,data):
  info=zipfile.ZipInfo(name,date_time=(2026,12,4,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o644<<16;z.writestr(info,data)
 with zipfile.ZipFile(target,'x') as z:
  for f in files:put(z,str(f.relative_to(repo)),f.read_bytes())
  put(z,'DELIVERY_README_ZH.md',readme.encode());put(z,'PACKAGE_MANIFEST.json',json.dumps(dict(files=manifest,private_data_included=False),indent=2).encode())
 with tempfile.TemporaryDirectory(prefix='er_curve_zip_check_') as tmp:
  tmp=Path(tmp)
  with zipfile.ZipFile(target) as z:
   assert z.testzip() is None;z.extractall(tmp)
  for f in manifest:assert digest(tmp/f['path'])==f['sha256']
  env=dict(os.environ,PY=sys.executable,PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
  q=subprocess.run(['bash','research/er_curve/reproduce.sh','selftest','--output',str(tmp/'bundle_selftest.json')],cwd=tmp,env=env,text=True,capture_output=True)
  (dest/'bundle_selftest.log').write_text(q.stdout+q.stderr);assert q.returncode==0
  check=json.loads((tmp/'bundle_selftest.json').read_text());assert check['status']=='passed'
  js(dest/'bundle_verification.json',dict(status='passed',zip_sha256=digest(target),zip_bytes=target.stat().st_size,entries=len(files)+2,manifest_hashes_match=True,extracted_entrypoint='PY=python bash research/er_curve/reproduce.sh selftest',selftest=check,private_files_absent=True))
 (dest/'SHA256SUMS.txt').write_text(digest(target)+'  '+target.name+'\n')
 (dest/'README_ZH.md').write_text(readme+'\nZIP实际解包、哈希核对和入口自检结果见bundle_verification.json。\n')
 print('PACKAGE PASSED',target.name,digest(target),target.stat().st_size,flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,required=True);a=p.parse_args();run(a.repo)
