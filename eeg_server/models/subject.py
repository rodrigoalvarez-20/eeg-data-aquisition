from pydantic import BaseModel


class RegisterSubjectModel(BaseModel):
    name: str
    lastname: str
    email: str
    dob: str
    gender: int = 1
    patologies: list = []
    languages: list = []


class AssignExperimentToSubject(BaseModel):
    id_subject: str
    id_experiment: str
