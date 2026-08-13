from pydantic import BaseModel


# Experimento como tal
class NewExperimentItem(BaseModel):
    id_subject: str # Sujeto de pruebas
    id_experiment: str # Experimento
    id_data_item: str # Item (imagen) del experimento
    id_user: str # Usuario/Administrador que realizo la prueba
    observations: list = []
    device_quality: float = 1.0
    item_status: int = 1
    duration: float
