"""Ecrit les metriques reellement mesurees du dernier entrainement dans model.md.

    python -m machine_learning.model_card
"""
import json

from configs import ROOT
from configs.logging_config import get_logger
from processing.metrics import pg

log = get_logger("model_card")
A, B = "<!-- resultats:debut -->", "<!-- resultats:fin -->"


def render(rows: list[tuple]) -> str:
    """`rows` : modeles d'un meme entrainement, tries par RMSE de test."""
    name, trained, _, _, _, _, _, train_rows, test_rows, a0, a1, t0, t1, version, _ = next(r for r in rows if r[2])
    out = [f"Entraînement du {trained:%Y-%m-%d %H:%M} UTC sur le dataset synthétique `{version}`.", "",
           f"- Entraînement et validation : {train_rows} lignes, du {a0} au {a1}", f"- Test : {test_rows} lignes, du {t0} au {t1}",
           f"- Modèle retenu d'après la validation : **`{name}`**", "", "| Modèle | MAE | RMSE | R² | RMSE validation | Hyperparamètres |", "|---|---:|---:|---:|---:|---|"]
    for m, _, champ, mae, rmse, r2, val, *_, params in rows:
        hp = ", ".join(f"{k}={v}" for k, v in json.loads(params).items())
        out.append(f"| {'**' + m + '**' if champ else m} | {mae:.3f} | {rmse:.3f} | {'non défini' if r2 is None else f'{r2:.3f}'} | {val:.3f} | {hp} |")
    best_ref = min(r[4] for r in rows if r[0] in ("moyenne_historique", "semaine_precedente"))
    rmse = next(r[4] for r in rows if r[2])
    diff = 100 * (1 - rmse / best_ref)
    out += ["", f"Sur le test, la RMSE du modèle retenu est {abs(diff):.1f} % {'plus basse' if diff >= 0 else 'plus haute'} que celle de la meilleure référence."]
    return "\n".join(out)


def update() -> None:
    with pg() as cur:
        cur.execute("""SELECT model_name, trained_at, is_champion, mae, rmse, r2, val_rmse, train_rows, test_rows, train_start, train_end, test_start, test_end,
                              dataset_version, hyperparameters FROM monitoring.ml_runs
                       WHERE training_id = (SELECT max(training_id) FROM monitoring.ml_runs) ORDER BY rmse""")
        rows = cur.fetchall()
    if not rows:
        raise SystemExit("Aucun entrainement enregistre")
    f = ROOT / "model.md"
    text = f.read_text(encoding="utf-8")
    f.write_text(text[:text.index(A) + len(A)] + "\n" + render(rows) + "\n" + text[text.index(B):], encoding="utf-8", newline="\n")
    log.info("model.md mis a jour")


if __name__ == "__main__":
    update()
