"""Change ONLY an isolated synthetic fixture configuration; no service start or external mail."""
from pathlib import Path
import os,json,sys
assert len(sys.argv)==3 and sys.argv[2] in ("quarantine","deliver")
d=Path(sys.argv[1]).resolve(strict=True)
base=Path(os.environ["LOCALAPPDATA"])/"KrasnodarMigration"/"production-profile-fixtures"
assert d.is_relative_to(base.resolve()) and not Path(sys.argv[1]).is_symlink()
p=d/"production-config.json";cfg=json.loads(p.read_text("utf-8-sig"))
assert cfg["project"].startswith("krasnodar-production-test-") and cfg["bind_address"]=="127.0.0.1" and cfg["smtp_host"]=="tlsmail" and cfg["smtp_tls_mode"]=="starttls"
cfg["mail_mode"]=sys.argv[2];cfg["mail_delivery_approval"]="explicit-mail-delivery-approved" if sys.argv[2]=="deliver" else ""
tmp=p.with_suffix(".tmp");tmp.write_text(json.dumps(cfg,indent=2),"utf8");os.replace(tmp,p)
print("Synthetic local fixture mail mode updated; no service action yet.")
