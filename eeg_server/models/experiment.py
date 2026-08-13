from pydantic import BaseModel


class NewExperiment(BaseModel):
    name: str
    characteristics: list = []
    items: list = []


class PrepareExperiment(BaseModel):
    id_subject: str