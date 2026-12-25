from pathlib import Path
import sys
sys.path.insert(0,"tools/production")
import prepare_profile as p
try:p.windows_private([Path(sys.argv[1])])
except ValueError:print("PASS broad synthetic ACL refused");sys.exit(0)
raise SystemExit(1)
