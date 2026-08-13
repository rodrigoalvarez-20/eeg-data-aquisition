from pydantic import BaseModel


## Elementos para visualizar en la prueba/experimento
class NewPatologyItem(BaseModel):
    label: str
    numeric_id: int
