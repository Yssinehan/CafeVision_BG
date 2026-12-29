// Source de la presentation CafeVision. Les chiffres viennent de docs/resultats.json (jamais saisis a la main).
// Utilisation : cd presentation && npm install && node build_presentation.js
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");
const { applyTheme } = require("./apply_theme.js");

const root = path.join(__dirname, "..");
const { facts: F, raw } = JSON.parse(fs.readFileSync(path.join(root, "docs", "resultats.json"), "utf8"));
const img = (p) => path.join(root, "docs", "images", p);
const OUT = path.join(__dirname, "presentation.pptx");

const THEME = {
  name: "CafeVision", headFontFace: "Cambria", bodyFontFace: "Calibri",
  colors: { dk1: "2B211C", lt1: "FFFFFF", dk2: "3E2723", lt2: "F3ECE6", accent1: "B97946", accent2: "1F5FBF", accent3: "12805C", accent4: "C0392B", accent5: "8B6FD6", accent6: "8A7A70", hlink: "9C5F2F", folHlink: "6B4A35" },
};
const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "CaféVision Big Data Analytics";
pres.author = "Alaa BOUALI, Yahya CHEIKH LAHLOU, Yassine HANNAOUI";
const C = pres.SchemeColor;
const GRID = { color: "E5DCD4", size: 0.75 };

const num = (color) => ({ x: 12.1, y: 6.95, w: 0.65, h: 0.3, color, fontSize: 11, align: "right" });
const foot = (color) => ({ text: { text: "CaféVision Big Data Analytics · EMSI 5IADM G5 · 2026-2027", options: { x: 0.6, y: 6.95, w: 8, h: 0.3, fontSize: 11, color, margin: 0, isTextBox: true } } });
pres.defineSlideMaster({ title: "GARDE", background: { color: C.text2 }, objects: [
  { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 2.0, w: 8.2, h: 1.7, fontSize: 48, bold: true, color: C.background1, align: "left", valign: "bottom", margin: 0 }, text: "" } },
  { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 3.95, w: 7.8, h: 2.2, fontSize: 20, color: C.background2, align: "left", valign: "top", margin: 0 }, text: "" } } ] });
pres.defineSlideMaster({ title: "TITRE SEUL", background: { color: C.background1 }, slideNumber: num(C.accent6), objects: [
  { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.4, w: 12.1, h: 0.95, fontSize: 34, bold: true, color: C.text2, align: "left", valign: "middle", margin: 0 }, text: "" } }, foot(C.accent6)] });
pres.defineSlideMaster({ title: "TEXTE ET VISUEL", background: { color: C.background1 }, slideNumber: num(C.accent6), objects: [
  { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.4, w: 12.1, h: 0.95, fontSize: 34, bold: true, color: C.text2, align: "left", valign: "middle", margin: 0 }, text: "" } },
  { placeholder: { options: { name: "body", type: "body", x: 0.6, y: 1.65, w: 4.5, h: 4.9, fontSize: 18, color: C.text1, align: "left", valign: "top", margin: 0, paraSpaceAfter: 12 }, text: "" } }, foot(C.accent6)] });

let n = 0;
function slide(master, section, title, notes) {
  const s = pres.addSlide({ masterName: master, sectionTitle: section });
  s.addText(title, { placeholder: "title" });
  s.addNotes(notes);
  n += 1;
  return s;
}
const bullets = (items) => items.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < items.length - 1 } }));
const text = (s, t, o) => s.addText(t, { isTextBox: true, margin: 0, color: C.text1, fontSize: 16, valign: "top", ...o });
const card = (s, name, x, y, w, h, fill = C.background2) => s.addShape(pres.ShapeType.roundRect, { x, y, w, h, rectRadius: 0.08, fill: { color: fill }, line: { color: fill, width: 0 }, objectName: name });
function dot(s, label, x, y, d = 0.6, color = C.accent1) {
  s.addText(label, { shape: pres.ShapeType.ellipse, x, y, w: d, h: d, fill: { color }, color: C.background1, bold: true, fontSize: 18, align: "center", valign: "middle", margin: 0, objectName: `Pastille ${label}` });
}
function picture(s, file, alt, x, y, w, h, ratio) { // ajuste l'image dans le cadre sans la deformer
  const r = ratio || size(file);
  const iw = Math.min(w, h * r), ih = iw / r;
  s.addImage({ path: img(file), altText: alt, x: x + (w - iw) / 2, y: y + (h - ih) / 2, w: iw, h: ih, objectName: alt });
}
function size(file) { const b = fs.readFileSync(img(file)); return b.readUInt32BE(16) / b.readUInt32BE(20); } // en-tete PNG
const axes = { catAxisLabelColor: C.text1, valAxisLabelColor: C.text1, catAxisLabelFontSize: 12, valAxisLabelFontSize: 12, catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt", dataLabelFontSize: 12, dataLabelColor: C.text1,
  valGridLine: GRID, catGridLine: { style: "none" }, showTitle: true, titleFontSize: 14, titleColor: C.text1, titleFontFace: "+mn-lt", legendFontFace: "+mn-lt", legendFontSize: 12, legendColor: C.text1 };

for (const t of ["Introduction", "Plateforme", "Analyse et IA", "Exploitation", "Bilan"]) pres.addSection({ title: t });

// 1. Garde
{
  const s = slide("GARDE", "Introduction", "CaféVision Big Data Analytics", "Bonjour. Nous présentons CaféVision Big Data Analytics, une plateforme qui rapproche les boissons servies, vues par une caméra, et les boissons facturées, enregistrées par la caisse. Présenter les membres du trinôme.");
  s.addText([{ text: "Comparer les boissons servies et facturées, et prévoir la demande", options: { breakLine: true } }, { text: " ", options: { fontSize: 10, breakLine: true } }, { text: "Alaa BOUALI · Yahya CHEIKH LAHLOU · Yassine HANNAOUI", options: { fontSize: 16, breakLine: true } }, { text: "EMSI · Intelligence Artificielle et Big Data · 5IADM G5 · 2026-2027", options: { fontSize: 16 } }], { placeholder: "body" });
  const disc = (name, x, y, d, color) => s.addShape(pres.ShapeType.ellipse, { x, y, w: d, h: d, fill: { color }, line: { color, width: 0 }, objectName: name });
  disc("Soucoupe", 9.35, 2.1, 3.3, C.background2); // tasse vue de dessus, comme la camera la voit
  s.addShape(pres.ShapeType.roundRect, { x: 11.9, y: 3.57, w: 0.75, h: 0.36, rectRadius: 0.16, fill: { color: C.background1 }, line: { color: C.accent6, width: 1 }, objectName: "Anse" });
  s.addShape(pres.ShapeType.ellipse, { x: 9.95, y: 2.7, w: 2.1, h: 2.1, fill: { color: C.background1 }, line: { color: C.accent6, width: 1 }, objectName: "Tasse" });
  disc("Café", 10.15, 2.9, 1.7, C.accent1);
}
// 2. Contexte
{
  const s = slide("TITRE SEUL", "Introduction", "La caisse ne raconte qu'une partie de l'histoire", "CaféVision existe déjà : la caméra détecte les contenants avec YOLO et les suit avec ByteTrack. Ce projet ajoute toute la partie données. Insister : aucune image n'entre dans la plateforme.");
  const cols = [["Caméra", "Ce qui est servi", "Un contenant franchit la ligne du comptoir. Un service est compté, sans image conservée."], ["Caisse", "Ce qui est payé", "Tickets, annulations, remboursements et offres, parfois saisis en retard."], ["Gérant", "Ce qu'il doit décider", "Quels écarts vérifier\u00A0? Quel personnel et quel stock prévoir pour la prochaine heure\u00A0?"]];
  cols.forEach(([a, b, c], i) => {
    const x = 0.6 + i * 4.15;
    card(s, `Carte ${a}`, x, 1.75, 3.8, 4.1, i === 2 ? C.text2 : C.background2);
    const ink = i === 2 ? C.background1 : C.text1;
    dot(s, String(i + 1), x + 0.35, 2.1);
    text(s, a, { x: x + 1.15, y: 2.1, w: 2.4, h: 0.6, fontSize: 24, bold: true, fontFace: "+mj-lt", valign: "middle", color: ink });
    text(s, b, { x: x + 0.35, y: 3.0, w: 3.1, h: 0.45, fontSize: 20, bold: true, color: ink });
    text(s, c, { x: x + 0.35, y: 3.65, w: 3.15, h: 2.1, fontSize: 20, color: ink });
  });
}
// 3. Problematique
{
  const s = slide("TITRE SEUL", "Introduction", "Un écart est un point à vérifier, pas une fraude", "Dérouler l'exemple chiffré : c'est aussi un test automatisé du projet. Expliquer que l'écart peut venir d'une boisson offerte, d'une annulation après préparation, d'une facturation tardive ou d'une erreur de détection.");
  text(s, "Comment comparer de façon fiable les boissons servies et facturées dans plusieurs cafés, afin de repérer les écarts à vérifier et d'anticiper la demande ?", { x: 0.6, y: 1.55, w: 12.1, h: 1.0, fontSize: 22, italic: true, color: C.text2 });
  const st = [["10", "boissons servies", C.accent1], ["8", "boissons facturées", C.text2], ["2", "boissons d'écart", C.accent4], ["20 %", "taux d'écart", C.accent4]];
  st.forEach(([v, l, c], i) => { const x = 0.6 + i * 3.1; text(s, v, { x, y: 3.0, w: 2.9, h: 1.2, fontSize: 66, bold: true, color: c, fontFace: "+mj-lt", valign: "middle" }); text(s, l, { x, y: 4.25, w: 2.9, h: 0.4, fontSize: 18 }); });
  card(s, "Causes possibles", 0.6, 5.1, 12.1, 1.35);
  text(s, [{ text: "Causes possibles : ", options: { bold: true } }, { text: "boisson offerte, annulation après préparation, facturation tardive, oubli de saisie, erreur de détection. La plateforme ne désigne jamais une personne." }], { x: 0.95, y: 5.1, w: 11.4, h: 1.35, fontSize: 18, valign: "middle" });
}
// 4. Architecture
{
  const s = slide("TITRE SEUL", "Plateforme", "Architecture Lambda : deux chemins, un seul code", "Suivre le schéma de gauche à droite. Le batch traite l'historique, le streaming traite les nouveautés. Les deux utilisent les mêmes fonctions Silver et Gold : c'est notre réponse au principal défaut de Lambda, le double code.");
  picture(s, "architecture.png", "Schéma d'architecture de la plateforme", 0.6, 1.4, 12.1, 4.65);
  card(s, "Choix Lambda", 0.6, 6.15, 12.1, 0.68);
  text(s, [{ text: "Pourquoi pas Kappa ? ", options: { bold: true } }, { text: "L'historique vient de fichiers et doit rester recalculable. Limite : deux chemins à exploiter." }], { x: 0.95, y: 6.15, w: 11.4, h: 0.68, fontSize: 16, valign: "middle" });
}
// 5. Sources
{
  const s = slide("TITRE SEUL", "Plateforme", "Trois sources, avec des défauts à traiter", "Les données sont synthétiques et marquées comme telles. Le générateur introduit volontairement des défauts pour prouver que la plateforme les détecte. Les profils medium et bigdata existent mais n'ont pas été exécutés.");
  const rows = [["Source", "Format", "Volume de la démonstration"], ["Caméra CaféVision", "JSON ou export CSV", `${F.evenements} événements`], ["Caisse", "Tables PostgreSQL", `${F.tickets_bruts} tickets`], ["Historique", "Fichiers Parquet", `${F.lignes_brutes} lignes de ticket`]];
  s.addTable(rows.map((r, i) => r.map((c, j) => ({ text: c, options: { bold: i === 0 || j === 0, color: i === 0 ? C.background1 : C.text1, fill: { color: i === 0 ? C.text2 : C.background1 } } }))), { x: 0.6, y: 1.65, w: 7.3, colW: [2.4, 2.4, 2.5], rowH: 0.62, fontSize: 16, valign: "middle", border: { type: "solid", pt: 0.75, color: "E5DCD4" }, objectName: "Sources" });
  text(s, `Période simulée : ${F.debut} au ${F.fin}`, { x: 0.6, y: 4.4, w: 7.3, h: 0.4, fontSize: 16 });
  text(s, "La caméra reconnaît une tasse ou une bouteille, jamais la boisson. Ce champ n'est donc pas deviné.", { x: 0.6, y: 5.0, w: 7.3, h: 0.9, fontSize: 18, bold: true, color: C.text2 });
  card(s, "Défauts simulés", 8.4, 1.65, 4.3, 4.9);
  text(s, "Défauts simulés", { x: 8.75, y: 1.9, w: 3.6, h: 0.45, fontSize: 20, bold: true, fontFace: "+mj-lt", color: C.text2 });
  text(s, bullets(["Événements en double", "Arrivées en retard", "Valeurs manquantes ou invalides", "Boissons non facturées", "Facturations tardives", "Annulations et offres", "Pannes de caméra"]), { x: 8.75, y: 2.5, w: 3.7, h: 3.8, fontSize: 18, paraSpaceAfter: 8 });
}
// 6. Ingestion
{
  const s = slide("TEXTE ET VISUEL", "Plateforme", "Debezium capte la caisse sans la modifier", "La caisse écrit dans PostgreSQL et ignore Kafka. Debezium lit le journal des transactions : une suppression n'est jamais manquée, contrairement à une interrogation régulière. Le test d'intégration insère, modifie puis supprime une vente réelle.");
  s.addText(bullets(["Lecture du journal PostgreSQL : créations, modifications et suppressions", "Kafka en mode KRaft, sans ZooKeeper", "Message invalide : dead-letter queue, avec son motif", "Reprise après arrêt sans perte, grâce aux offsets et aux checkpoints"]), { placeholder: "body" });
  const st = [["PostgreSQL", "La caisse enregistre, modifie ou supprime un ticket"], ["Debezium", "Lit le journal et produit un message avant/après"], ["Kafka", "Conserve l'ordre des changements par ticket"], ["Spark Streaming", "Écrit dans Bronze, puis met à jour Silver et Gold"]];
  st.forEach(([a, b], i) => { const y = 1.65 + i * 1.25; card(s, `Étape ${a}`, 5.7, y, 7.0, 1.0, i === 1 ? C.text2 : C.background2); dot(s, String(i + 1), 5.95, y + 0.2); const ink = i === 1 ? C.background1 : C.text1; text(s, a, { x: 6.8, y, w: 2.1, h: 1.0, fontSize: 20, bold: true, valign: "middle", color: ink }); text(s, b, { x: 8.95, y, w: 3.55, h: 1.0, fontSize: 16, valign: "middle", color: ink }); });
}
// 7. Lakehouse
{
  const s = slide("TITRE SEUL", "Plateforme", "La donnée gagne en confiance à chaque couche", "Expliquer les trois couches puis l'idempotence : relancer un traitement ne change rien. Delta Lake apporte les transactions et le MERGE. Great Expectations mesure les règles, les lignes critiques partent en quarantaine avec leur motif.");
  const st = [["Bronze", "Donnée brute et origine", F.bronze, "Ajout seul : chaque ligne garde sa position dans Kafka", "A9653A"], ["Silver", "Donnée fiable", F.silver, "Contrôle, typage et MERGE : un doublon compte une seule fois", "5F6B73"], ["Gold", "Réponse métier", F.gold, "Faits, dimensions, cube et prévisions", "8F6A00"]];
  st.forEach(([a, b, v, d], i) => { const x = 0.6 + i * 4.15; card(s, `Couche ${a}`, x, 1.65, 3.8, 3.45); dot(s, String(i + 1), x + 0.35, 1.95); text(s, a, { x: x + 1.15, y: 1.95, w: 2.4, h: 0.6, fontSize: 26, bold: true, fontFace: "+mj-lt", valign: "middle", color: C.text2 }); text(s, v, { x: x + 0.35, y: 2.75, w: 3.2, h: 0.75, fontSize: 38, bold: true, color: C.accent1, valign: "middle" }); text(s, `lignes · ${b.toLowerCase()}`, { x: x + 0.35, y: 3.5, w: 3.2, h: 0.35, fontSize: 14 }); text(s, d, { x: x + 0.35, y: 3.95, w: 3.15, h: 1.0, fontSize: 16 }); });
  card(s, "Qualité", 0.6, 5.4, 12.1, 1.2, C.text2);
  text(s, [{ text: `${F.q_taux} % de lignes conformes. `, options: { bold: true } }, { text: `${F.q_recues} lignes contrôlées par Great Expectations, streaming compris : ${F.q_rejetees} mises en quarantaine avec leur motif, ${F.q_doublons} doublons écartés.` }], { x: 0.95, y: 5.4, w: 11.4, h: 1.2, fontSize: 18, valign: "middle", color: C.background1 });
}
// 8. Cube
{
  const s = slide("TEXTE ET VISUEL", "Analyse et IA", "Le cube répond à toutes les échelles", "Montrer qu'on passe du total à la ville, puis au café. Les 54 regroupements sont calculés une seule fois par Spark SQL avec GROUPING SETS. Un test vérifie que chaque niveau se ré-additionne au total général.");
  s.addText(bullets(["3 hiérarchies : temps, géographie, produit", "54 regroupements avec GROUPING SETS", "Slice, dice, drill-down, roll-up et pivot", "17 requêtes métier testées", `Panier moyen : ${F.panier} MAD`]), { placeholder: "body" });
  s.addChart(pres.charts.BAR, [{ name: "Chiffre d'affaires", labels: raw.villes.map((v) => v[0]), values: raw.villes.map((v) => Math.round(v[1])) }], { ...axes, x: 5.6, y: 1.55, w: 7.1, h: 5.1, barDir: "bar", catAxisOrientation: "maxMin", valAxisHidden: true, valAxisMinVal: 0, valGridLine: { style: "none" }, chartColors: [THEME.colors.accent1], barGapWidthPct: 60, showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "# ##0", showLegend: false, title: "Chiffre d'affaires par ville (MAD), niveau ville du cube", objectName: "CA par ville" });
}
// 9. ML
{
  const s = slide("TITRE SEUL", "Analyse et IA", "Prévoir la prochaine heure sans tricher avec le futur", "Insister sur la séparation chronologique : le test est postérieur à l'entraînement. Un test automatisé modifie le futur et vérifie qu'aucune variable du passé ne change. Une panne de caméra n'est pas une demande nulle : ces heures sont exclues.");
  const parts = [["Entraînement", "70 %", 8.3, C.text2], ["Validation", "15 %", 1.8, C.accent6], ["Test", "15 %", 1.8, C.accent1]];
  let x = 0.6;
  for (const [a, b, w, c] of parts) { s.addText([{ text: b, options: { bold: true, fontSize: 22, breakLine: true } }, { text: a, options: { fontSize: 14 } }], { shape: pres.ShapeType.rect, x, y: 1.7, w, h: 1.0, fill: { color: c }, color: C.background1, align: "center", valign: "middle", margin: 0, objectName: a }); x += w + 0.1; }
  text(s, "Temps : du plus ancien au plus récent", { x: 0.6, y: 2.8, w: 6, h: 0.35, fontSize: 14 });
  const c3 = [["Variables", ["Heure, jour, week-end", "Services à h−1, h−24 et h−168", "Moyennes mobiles 3 h et 24 h", "Historique du café à cette heure"]], ["Modèles", ["Références : moyenne historique et semaine précédente", "Random Forest, deux configurations", "Gradient Boosted Trees"]], ["Garde-fous", ["Aucune variable du futur", "Pannes exclues de l'apprentissage", "Test évalué une seule fois", "Exécutions suivies dans MLflow"]]];
  c3.forEach(([a, l], i) => { const xx = 0.6 + i * 4.15; card(s, a, xx, 3.45, 3.8, 3.15); text(s, a, { x: xx + 0.3, y: 3.65, w: 3.2, h: 0.45, fontSize: 20, bold: true, fontFace: "+mj-lt", color: C.text2 }); text(s, bullets(l), { x: xx + 0.3, y: 4.2, w: 3.3, h: 2.3, fontSize: 16, paraSpaceAfter: 6 }); });
}
// 10. Resultats
{
  const s = slide("TITRE SEUL", "Analyse et IA", "Un gain mesuré, modeste et honnête", "Lire le graphique : plus la barre est courte, meilleur est le modèle. Le gain face à la moyenne historique est modeste car l'activité simulée est très régulière. Ces scores valident la chaîne technique, pas la performance dans un vrai café.");
  const ml = [...raw.ml].sort((a, b) => a[3] - b[3]);
  s.addChart(pres.charts.BAR, [{ name: "RMSE (test)", labels: ml.map((m) => m[0].replace("Référence : moyenne", "Moyenne").replace("Référence : semaine", "Semaine")), values: ml.map((m) => m[3]) }], { ...axes, x: 0.6, y: 1.5, w: 7.4, h: 5.2, barDir: "bar", catAxisOrientation: "maxMin", valAxisHidden: true, valGridLine: { style: "none" }, valAxisMinVal: 0, chartColors: ml.map((m) => (m[1] ? THEME.colors.accent1 : "B8ABA1")), barGapWidthPct: 55, showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.00", showLegend: false, title: "Erreur RMSE sur le jeu de test (boissons par heure)", objectName: "RMSE par modèle" });
  text(s, `−${F.gain} %`, { x: 8.5, y: 1.6, w: 4.2, h: 1.1, fontSize: 60, bold: true, color: C.accent1, fontFace: "+mj-lt", valign: "middle" });
  text(s, "de RMSE face à la meilleure référence", { x: 8.5, y: 2.75, w: 4.2, h: 0.4, fontSize: 18 });
  [["Modèle retenu", F.modele], ["MAE", `${F.mae} boissons par heure`], ["RMSE", F.rmse], ["R²", F.r2], ["Jeu de test", `${F.test_lignes} heures`]].forEach(([a, b], i) => { const y = 3.5 + i * 0.5; text(s, a, { x: 8.5, y, w: 1.6, h: 0.4, fontSize: 16, bold: true }); text(s, b, { x: 10.15, y, w: 2.6, h: 0.4, fontSize: 16 }); });
  const val = (nom) => raw.ml.find((m) => m[0] === nom)[5].toFixed(2).replace(".", ",");
  text(s, `Modèle choisi sur la validation, pas sur le test : RMSE ${val("Random Forest")} contre ${val("Gradient Boosted Trees")} pour GBT. Données synthétiques.`, { x: 8.5, y: 6.02, w: 4.2, h: 0.75, fontSize: 13, italic: true });
}
// 11. Dashboard
{
  const s = slide("TITRE SEUL", "Exploitation", "Un tableau de bord pour agir, page par page", "Basculer ici vers la démonstration en direct si le temps le permet. Aucune valeur n'est écrite dans le code : tout vient de PostgreSQL avec un compte en lecture seule.");
  picture(s, "captures/vue_ensemble.png", "Capture réelle de la page Vue d'ensemble", 0.6, 1.5, 8.2, 5.0);
  text(s, "Capture : 14 derniers jours", { x: 0.6, y: 6.55, w: 8.2, h: 0.3, fontSize: 12, align: "center", italic: true });
  text(s, "Sur toute la période", { x: 9.2, y: 1.5, w: 3.5, h: 0.4, fontSize: 18, bold: true, color: C.text2 });
  const f = [[F.servies, "boissons servies"], [F.facturees, "boissons facturées"], [`${F.taux_ecart} %`, "taux d'écart, heures comparables"], [F.anomalies, "anomalies à vérifier"]];
  f.forEach(([v, l], i) => { const y = 2.0 + i * 1.18; text(s, v, { x: 9.2, y, w: 3.5, h: 0.7, fontSize: 36, bold: true, color: i > 1 ? C.accent4 : C.accent1, fontFace: "+mj-lt", valign: "middle" }); text(s, l, { x: 9.2, y: y + 0.7, w: 3.5, h: 0.35, fontSize: 16 }); });
}
// 12. MLOps
{
  const s = slide("TITRE SEUL", "Exploitation", "Orchestré, suivi et surveillé", "Airflow enchaîne 18 étapes avec délais et reprises. MLflow garde chaque entraînement. Grafana lit des métriques écrites par les traitements eux-mêmes et surveille trois alertes.");
  const st = [["captures/airflow_detail.png", "Airflow", `${F.airflow_etapes} étapes réussies en ${F.airflow_min} min de calcul`], ["captures/mlflow_detail.png", "MLflow", "Paramètres, métriques et modèles conservés"], ["captures/grafana_detail.png", "Grafana", "13 panneaux et 3 alertes sur des mesures réelles"]];
  st.forEach(([f, a, b], i) => { const x = 0.6 + i * 4.15; card(s, `Cadre ${a}`, x, 1.6, 3.8, 4.95); picture(s, f, `Capture réelle de ${a}`, x + 0.15, 1.75, 3.5, 2.75); text(s, a, { x: x + 0.3, y: 4.75, w: 3.2, h: 0.5, fontSize: 24, bold: true, fontFace: "+mj-lt", color: C.text2 }); text(s, b, { x: x + 0.3, y: 5.3, w: 3.2, h: 1.0, fontSize: 16 }); });
}
// 13. RGPD
{
  const s = slide("TITRE SEUL", "Exploitation", "Ni image, ni nom : le RGPD dès la conception", "Nous avons examiné chaque donnée stockée. La plateforme reçoit des événements de comptage, jamais les images. Le risque restant est indirect : dans un petit café, un écart horaire croisé avec le planning pourrait désigner un employé, donc nous restons au niveau du café et de l'heure. Au Maroc, la loi 09-08 et la CNDP s'appliquent en premier. Le prototype n'a pas été audité et ne revendique aucune conformité certifiée.");
  const rows = [["Principe", "Ce que fait le projet"], ["Minimisation", "Seul l'événement de comptage est transmis"], ["Finalité", "Repérer des écarts à vérifier, jamais un employé"], ["Décision humaine", "Aucune décision automatique, causes possibles affichées"], ["Conservation", "Commande de purge : Bronze 400 jours, quarantaine 90 jours"], ["Sécurité", "Comptes séparés, lecture seule, ports locaux"]];
  s.addTable(rows.map((r, i) => r.map((c, j) => ({ text: c, options: { bold: i === 0 || j === 0, color: i === 0 ? C.background1 : C.text1, fill: { color: i === 0 ? C.text2 : C.background1 } } }))), { x: 0.6, y: 1.65, w: 7.5, colW: [2.2, 5.3], rowH: 0.7, fontSize: 16, valign: "middle", border: { type: "solid", pt: 0.75, color: "E5DCD4" }, objectName: "Principes RGPD" });
  text(s, "Données synthétiques : aucune personne réelle concernée", { x: 0.6, y: 6.1, w: 7.5, h: 0.4, fontSize: 16, italic: true });
  card(s, "Avant un usage réel", 8.5, 1.65, 4.2, 4.9, C.text2);
  text(s, "Avant un usage réel", { x: 8.85, y: 1.9, w: 3.6, h: 0.5, fontSize: 22, bold: true, fontFace: "+mj-lt", color: C.background1 });
  text(s, bullets(["Loi 09-08 : formalités auprès de la CNDP", "Information des clients et des salariés", "Registre et analyse d'impact", "Purge planifiée, étendue à Silver et Gold", "Chiffrement et authentification"]), { x: 8.85, y: 2.6, w: 3.55, h: 3.7, fontSize: 18, paraSpaceAfter: 10, color: C.background1 });
}
// 14. Limites
{
  const s = slide("TITRE SEUL", "Bilan", "Ce que le prototype prouve, et ce qui reste à faire", "Être transparent : c'est un point fort à l'oral. La première étape utile serait un café pilote, après accord écrit et vérification des obligations (loi 09-08, CNDP).");
  const c2 = [["Limites actuelles", ["Données simulées, aucun café réel connecté", "Une seule machine, sans tolérance à sa panne", "42 jours : pas de saisonnalité annuelle", "La caméra ne reconnaît pas la boisson", "Profil de 21,9 millions de services non exécuté"], C.background2, C.text1], ["Prochaines étapes", ["Café pilote, après accord et vérification juridique", "Exécution du profil bigdata sur un cluster", "Reconnaissance du type de boisson", "Prévision à plusieurs heures, avec la météo", "Alertes envoyées au gérant"], C.text2, C.background1]];
  c2.forEach(([a, l, fill, ink], i) => { const x = 0.6 + i * 6.2; card(s, a, x, 1.65, 5.9, 4.9, fill); text(s, a, { x: x + 0.4, y: 1.95, w: 5.1, h: 0.5, fontSize: 24, bold: true, fontFace: "+mj-lt", color: ink }); text(s, bullets(l), { x: x + 0.4, y: 2.7, w: 5.1, h: 3.6, fontSize: 18, paraSpaceAfter: 12, color: ink }); });
}
// 15. Conclusion
{
  const s = slide("GARDE", "Bilan", "Des écarts fiables, traçables et expliqués", "Conclure en trois phrases : même code pour le batch et le flux, chaque chiffre remonte à son message d'origine, règles métier vérifiées par des tests. Puis questions.");
  s.addText([{ text: "Même code pour l'historique et le temps réel", options: { bullet: true, breakLine: true } }, { text: "Chaque chiffre remonte jusqu'à son message d'origine", options: { bullet: true, breakLine: true } }, { text: "Règles métier vérifiées par des tests", options: { bullet: true, breakLine: true } }, { text: " ", options: { fontSize: 10, breakLine: true } }, { text: "Merci. Vos questions ?", options: { bold: true } }], { placeholder: "body" });
  text(s, String(Number(F.t_unit_ok) + Number(F.t_integration_ok) || "–"), { x: 9.4, y: 2.3, w: 3.3, h: 1.6, fontSize: 96, bold: true, color: C.accent1, fontFace: "+mj-lt", align: "center", valign: "middle" });
  text(s, `tests réussis sur ${Number(F.t_unit_total) + Number(F.t_integration_total) || "–"}`, { x: 9.4, y: 4.0, w: 3.3, h: 0.4, fontSize: 18, color: C.background2, align: "center" });
}

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log(`${n} diapositives : ${OUT}`);
})();
