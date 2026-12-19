"""Remplit REQUIREMENTS_CHECKLIST.md et l'en-tete de PROJECT_STATUS.md avec docs/resultats.json et docs/verifications.json.

docs/verifications.json contient les constats faits a la main (commande lancee, resultat observe, statut).
Une cle manquante arrete le script : aucun resultat ne peut etre suppose.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
facts = json.loads((ROOT / "docs" / "resultats.json").read_text(encoding="utf-8"))["facts"] | json.loads((ROOT / "docs" / "verifications.json").read_text(encoding="utf-8"))


def fill(name: str) -> str:
    return re.sub(r"\{\{(\w+)\}\}", lambda m: str(facts[m[1]]), (ROOT / "docs" / "livrables" / name).read_text(encoding="utf-8"))


(ROOT / "REQUIREMENTS_CHECKLIST.md").write_text(fill("requirements_checklist.md"), encoding="utf-8", newline="\n")
status = ROOT / "PROJECT_STATUS.md"
old = status.read_text(encoding="utf-8")
status.write_text(fill("project_status.md") + old[old.index("## Inventaire du dossier"):], encoding="utf-8", newline="\n")
print("REQUIREMENTS_CHECKLIST.md et PROJECT_STATUS.md mis a jour")
