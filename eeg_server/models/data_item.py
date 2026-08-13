from pydantic import BaseModel


## Elementos para visualizar en la prueba/experimento
class NewExperimentItem(BaseModel):
    image: str
    label: str
    difficulty_level: int = 1
    language: str
