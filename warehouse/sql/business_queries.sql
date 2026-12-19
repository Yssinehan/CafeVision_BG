-- Requêtes métier CaféVision, dialecte Spark SQL, exécutées sur les tables Gold.
-- Exécution : python -m warehouse.run_queries   (chaque requête est aussi exécutée par les tests)

-- name: q01_ca_journalier
-- Chiffre d'affaires net, tickets et panier moyen par jour.
SELECT business_date, SUM(revenue) AS revenue, SUM(tickets) AS tickets, ROUND(SUM(revenue) / NULLIF(SUM(tickets), 0), 2) AS avg_basket
FROM gold_daily_sales GROUP BY business_date ORDER BY business_date;

-- name: q02_classement_cafes
-- Classement des établissements par chiffre d'affaires et part dans la chaîne.
SELECT c.cafe_name, l.city, SUM(s.net_amount) AS revenue, ROUND(100 * SUM(s.net_amount) / SUM(SUM(s.net_amount)) OVER (), 2) AS share_pct,
       RANK() OVER (ORDER BY SUM(s.net_amount) DESC) AS revenue_rank
FROM fact_sales s JOIN dim_cafe c USING (cafe_id) JOIN dim_location l USING (location_id)
GROUP BY c.cafe_name, l.city ORDER BY revenue_rank;

-- name: q03_top_produits
-- Produits les plus vendus, en volume puis en valeur.
SELECT p.product_name, p.category, SUM(s.billed_quantity) AS drinks, SUM(s.net_amount) AS revenue
FROM fact_sales s JOIN dim_product p USING (product_id) GROUP BY p.product_name, p.category ORDER BY drinks DESC, revenue DESC LIMIT 10;

-- name: q04_heures_de_pointe
-- Boissons servies en moyenne par heure d'ouverture et par café.
SELECT time_key AS hour, ROUND(AVG(served_drinks), 2) AS avg_served, MAX(served_drinks) AS max_served
FROM fact_reconciliation WHERE is_comparable GROUP BY time_key ORDER BY avg_served DESC;

-- name: q05_semaine_vs_weekend
-- Chiffre d'affaires moyen par café et par jour, semaine contre week-end.
WITH d AS (SELECT cafe_id, date_key, SUM(net_amount) AS revenue FROM fact_sales GROUP BY cafe_id, date_key)
SELECT CASE WHEN dd.is_weekend THEN 'Week-end' ELSE 'Semaine' END AS period, COUNT(DISTINCT d.date_key) AS days, ROUND(AVG(d.revenue), 2) AS avg_daily_revenue
FROM d JOIN dim_date dd USING (date_key) GROUP BY dd.is_weekend;

-- name: q06_evolution_hebdomadaire
-- Évolution du chiffre d'affaires d'une semaine ISO à l'autre (les semaines incomplètes sont signalées).
WITH w AS (SELECT dd.iso_year, dd.iso_week, SUM(s.net_amount) AS revenue, COUNT(DISTINCT s.date_key) AS days FROM fact_sales s JOIN dim_date dd USING (date_key) GROUP BY dd.iso_year, dd.iso_week)
SELECT iso_year, iso_week, days, revenue, ROUND(100 * (revenue / LAG(revenue) OVER (ORDER BY iso_year, iso_week) - 1), 2) AS growth_pct, days < 7 AS is_partial FROM w ORDER BY iso_year, iso_week;

-- name: q07_ecart_par_cafe
-- Écart entre boissons servies et facturées sur les heures comparables ; taux NULL si rien n'a été servi.
SELECT cafe_id, SUM(served_drinks) AS served, SUM(billed_drinks) AS billed, SUM(gap) AS gap, ROUND(100 * SUM(gap) / NULLIF(SUM(served_drinks), 0), 2) AS gap_rate_pct,
       SUM(unexplained_gap) AS unexplained_gap, ROUND(SUM(estimated_loss), 2) AS estimated_loss
FROM fact_reconciliation WHERE is_comparable GROUP BY cafe_id ORDER BY gap_rate_pct DESC;

-- name: q08_anomalies_prioritaires
-- Anomalies confirmées de priorité haute, les plus importantes d'abord.
SELECT business_date, business_hour, cafe_id, anomaly_type, magnitude, estimated_loss, possible_causes
FROM gold_anomalies WHERE priority = 'haute' AND gap_status = 'confirme' ORDER BY ABS(magnitude) DESC, business_date LIMIT 20;

-- name: q09_slice_casablanca
-- SLICE : une seule dimension fixée (ville = Casablanca).
SELECT full_date, billed_drinks, revenue FROM cube_sales
WHERE time_level = 'jour' AND geo_level = 'ville' AND product_level = 'total' AND city = 'Casablanca' ORDER BY full_date;

-- name: q10_dice_cafe_matin
-- DICE : plusieurs dimensions restreintes (deux villes, catégorie Café, heures du matin).
SELECT city, hour, billed_drinks, revenue FROM cube_sales
WHERE time_level = 'heure' AND geo_level = 'ville' AND product_level = 'categorie' AND city IN ('Casablanca', 'Rabat') AND category = 'Café' AND hour BETWEEN 7 AND 11 ORDER BY city, hour;

-- name: q11_drill_down_annee_mois_jour
-- DRILL-DOWN : de l'année au mois puis au jour.
SELECT time_level, year, month, full_date, billed_drinks, revenue FROM cube_sales
WHERE geo_level = 'total' AND product_level = 'total' AND time_level IN ('annee', 'mois', 'jour') ORDER BY CASE time_level WHEN 'annee' THEN 1 WHEN 'mois' THEN 2 ELSE 3 END, year, month, full_date;

-- name: q12_roll_up_produit_categorie
-- ROLL-UP : produit vers catégorie vers total.
SELECT p.category, p.product_name, SUM(s.billed_quantity) AS drinks, SUM(s.net_amount) AS revenue, GROUPING_ID(p.category, p.product_name) AS level
FROM fact_sales s JOIN dim_product p USING (product_id) GROUP BY ROLLUP (p.category, p.product_name) ORDER BY p.category NULLS LAST, level, revenue DESC;

-- name: q13_pivot_categorie_ville
-- PIVOT : catégories en lignes, jours de la semaine en colonnes.
SELECT * FROM (SELECT p.category, dd.day_of_week, s.net_amount FROM fact_sales s JOIN dim_product p USING (product_id) JOIN dim_date dd USING (date_key))
PIVOT (SUM(net_amount) FOR day_of_week IN (1 AS lun, 2 AS mar, 3 AS mer, 4 AS jeu, 5 AS ven, 6 AS sam, 7 AS dim)) ORDER BY category;

-- name: q14_cube_ville_categorie
-- CUBE : toutes les combinaisons ville x catégorie, sous-totaux compris.
SELECT COALESCE(city, 'Toutes') AS city, COALESCE(category, 'Toutes') AS category, billed_drinks, revenue
FROM cube_city_category_month WHERE grouping_level IN (1, 3, 5, 7) ORDER BY city, category;

-- name: q15_prevision_vs_reel
-- Erreur des modèles sur la période de test.
SELECT model_name, COUNT(*) AS n, ROUND(AVG(ABS(predicted_drinks - actual_drinks)), 3) AS mae, ROUND(SQRT(AVG(POWER(predicted_drinks - actual_drinks, 2))), 3) AS rmse
FROM gold_predictions WHERE prediction_type = 'test' AND actual_drinks IS NOT NULL GROUP BY model_name ORDER BY rmse;

-- name: q16_besoin_stock_horaire
-- Aide au stock : consommation quotidienne moyenne et pic journalier par café et par produit.
WITH d AS (SELECT cafe_id, product_id, date_key, SUM(billed_quantity + offered_quantity) AS units FROM fact_sales GROUP BY cafe_id, product_id, date_key)
SELECT d.cafe_id, p.product_name, ROUND(AVG(units), 1) AS avg_daily_units, MAX(units) AS peak_daily_units, CEIL(PERCENTILE(units, 0.95)) AS suggested_daily_stock
FROM d JOIN dim_product p USING (product_id) GROUP BY d.cafe_id, p.product_name ORDER BY d.cafe_id, avg_daily_units DESC;

-- name: q17_recouvrement_lambda
-- Contrôle Lambda : part des faits vus par le batch, le streaming ou les deux.
SELECT fact, lambda_origin, SUM(row_count) AS row_count FROM gold_lambda_overlap GROUP BY fact, lambda_origin ORDER BY fact, lambda_origin;
