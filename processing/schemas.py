"""Schemas explicites des charges utiles (aucune inference) et cles metier."""
from pyspark.sql import types as T

S, D, B, I, L = T.StringType(), T.DoubleType(), T.BooleanType(), T.IntegerType(), T.LongType()


def struct(**fields) -> T.StructType:
    return T.StructType([T.StructField(k, v) for k, v in fields.items()])


CAMERA = struct(event_id=S, cafe_id=S, camera_id=S, session_id=S, timestamp=S, object_type=S, track_id=L, confidence=D,
                direction=S, countable=B, event_type=S, source=S, received_at=S)
# Les montants restent des chaines a la lecture : Debezium les emet ainsi (decimal.handling.mode=string)
TRANSACTION = struct(transaction_id=S, cafe_id=S, transaction_ts=S, status=S, total_amount=S, refund_amount=S, currency=S,
                     payment_method=S, updated_at=S)
ITEM = struct(item_id=S, transaction_id=S, product_id=S, quantity=S, unit_price=S, discount_amount=S, line_amount=S,
              is_offered=B, updated_at=S)

PAYLOADS = {"camera_events": CAMERA, "transactions": TRANSACTION, "transaction_items": ITEM}
KEYS = {"camera_events": "event_id", "transactions": "transaction_id", "transaction_items": "item_id"}
ENTITIES = tuple(PAYLOADS)
