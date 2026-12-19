-- Base de caisse (source operationnelle capturee par Debezium)
CREATE SCHEMA pos;

CREATE TABLE pos.cafes (
  cafe_id text PRIMARY KEY,
  cafe_name text NOT NULL,
  city text NOT NULL,
  opening_hour int NOT NULL CHECK (opening_hour BETWEEN 0 AND 23),
  closing_hour int NOT NULL CHECK (closing_hour BETWEEN 1 AND 24)
);
CREATE TABLE pos.products (
  product_id text PRIMARY KEY,
  product_name text NOT NULL,
  category text NOT NULL,
  unit_price numeric(10,2) NOT NULL CHECK (unit_price >= 0)
);
CREATE TABLE pos.transactions (
  transaction_id text PRIMARY KEY,
  cafe_id text NOT NULL REFERENCES pos.cafes,
  transaction_ts timestamptz NOT NULL,
  status text NOT NULL CHECK (status IN ('paid','cancelled','refunded','pending')),
  total_amount numeric(12,2) NOT NULL CHECK (total_amount >= 0),
  refund_amount numeric(12,2) NOT NULL DEFAULT 0 CHECK (refund_amount >= 0 AND refund_amount <= total_amount),
  currency text NOT NULL DEFAULT 'MAD',
  payment_method text,
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE pos.transaction_items (
  item_id text PRIMARY KEY,
  transaction_id text NOT NULL REFERENCES pos.transactions ON DELETE CASCADE,
  product_id text NOT NULL REFERENCES pos.products,
  quantity int NOT NULL CHECK (quantity > 0),
  unit_price numeric(10,2) NOT NULL CHECK (unit_price >= 0),
  discount_amount numeric(10,2) NOT NULL DEFAULT 0 CHECK (discount_amount >= 0),
  line_amount numeric(12,2) NOT NULL CHECK (line_amount >= 0),
  is_offered boolean NOT NULL DEFAULT false,
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ON pos.transactions (cafe_id, transaction_ts);
CREATE INDEX ON pos.transaction_items (transaction_id);

-- Chaque correction de caisse avance la version de la ligne
CREATE FUNCTION pos.touch_updated_at() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN NEW.updated_at := clock_timestamp(); RETURN NEW; END $$;
CREATE TRIGGER trg_tx_touch BEFORE UPDATE ON pos.transactions FOR EACH ROW EXECUTE FUNCTION pos.touch_updated_at();
CREATE TRIGGER trg_item_touch BEFORE UPDATE ON pos.transaction_items FOR EACH ROW EXECUTE FUNCTION pos.touch_updated_at();

-- Image complete de la ligne avant UPDATE/DELETE, necessaire pour traiter les suppressions
ALTER TABLE pos.transactions REPLICA IDENTITY FULL;
ALTER TABLE pos.transaction_items REPLICA IDENTITY FULL;
CREATE PUBLICATION cafevision_pub FOR TABLE pos.transactions, pos.transaction_items;

GRANT USAGE ON SCHEMA pos TO pos_app, debezium;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA pos TO pos_app;
GRANT SELECT ON pos.transactions, pos.transaction_items TO debezium;
