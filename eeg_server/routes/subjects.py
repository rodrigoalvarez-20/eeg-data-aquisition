from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from datetime import datetime
from bson.objectid import ObjectId

## Custom imports
from models.subject import RegisterSubjectModel, AssignExperimentToSubject
from utils.auth import validate_request
from utils.decorator import service_decorator
from utils.db_projections import get_experiment_info_for_user

subjects_router = APIRouter(prefix="/subjects")


@subjects_router.get("/")
@service_decorator("subjects")
def list_subjects(request: Request, limit=100, page=1, db=None):
    auth_status = validate_request(request)
    if auth_status["status"] != 200:
        return JSONResponse(
            status_code=auth_status["status"], content={"error": auth_status["error"]}
        )
    elif "role" not in auth_status or auth_status["role"] != "admin":
        return JSONResponse(
            status_code=403,
            content={
                "error": "No cuenta con los privilegios necesarios para realizar la operacion"
            },
        )

    available_subjects = [
        {**x, "_id": str(x["_id"])}
        for x in list(db.find({}).limit(limit).skip(limit * (max(0, page - 1))))
    ]

    total_items = len(available_subjects)

    return JSONResponse(
        status_code=200,
        content={
            "message": "Se han obtenido correctamente los datos",
            "total": total_items,
            "items": available_subjects,
        },
    )


@subjects_router.post("/new")
@service_decorator("subjects")
def create_new_subject(subject_data: RegisterSubjectModel, request: Request, db=None):
    auth_status = validate_request(request)
    if auth_status["status"] != 200:
        return JSONResponse(
            status_code=auth_status["status"], content={"error": auth_status["error"]}
        )
    elif "role" not in auth_status or auth_status["role"] != "admin":
        return JSONResponse(
            status_code=403,
            content={
                "error": "No cuenta con los privilegios necesarios para realizar la operacion"
            },
        )

    existing_subject = db.find_one({"email": subject_data.email})

    if existing_subject:
        return JSONResponse(
            status_code=409, content={"error": "El sujeto ya se encuentra registrado"}
        )

    new_subject = subject_data.model_dump()

    new_subject["experiments"] = []
    new_subject["date_created"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    inserted_subject = db.insert_one(new_subject)

    if not inserted_subject.inserted_id:
        return JSONResponse(
            status_code=500,
            content={"error": "Ha ocurrido un error al crear el registro"},
        )

    new_subject["_id"] = str(inserted_subject.inserted_id)

    return JSONResponse(
        status_code=201,
        content={
            "message": "Se ha creado correctamente el registro",
            "subject": new_subject,
        },
    )


@subjects_router.post("/assign_experiment")
@service_decorator("subjects", mongo_connection=True)
def assign_experiment_to_subject(
    exp_data: AssignExperimentToSubject, request: Request, db=None
):
    auth_status = validate_request(request)
    if auth_status["status"] != 200:
        return JSONResponse(
            status_code=auth_status["status"], content={"error": auth_status["error"]}
        )
    elif "role" not in auth_status or auth_status["role"] != "admin":
        return JSONResponse(
            status_code=403,
            content={
                "error": "No cuenta con los privilegios necesarios para realizar la operacion"
            },
        )

    existing_subject = db["subjects"].find_one({"_id": ObjectId(exp_data.id_subject)})

    if not existing_subject:
        return JSONResponse(
            status_code=404, content={"error": "El sujeto no se encuentra registrado"}
        )

    found_experiment = db["experiments"].find_one(
        {"_id": ObjectId(exp_data.id_experiment)}
    )

    if not found_experiment:
        return JSONResponse(
            status_code=404,
            content={"error": "No se ha encontrado informacion del experimento"},
        )

    op_status = db["subjects"].update_one(
        {"_id": ObjectId(exp_data.id_subject)},
        {"$push": {"experiments": exp_data.id_experiment}},
    )

    if op_status.modified_count < 1:
        return JSONResponse(
            status_code=404, content={"error": "No se ha podido actualizar el registro"}
        )

    # Crear elementos en tabla intermedia
    experiment_data_query = get_experiment_info_for_user(exp_data.id_experiment)

    experiment_items = list(db["experiments"].aggregate(experiment_data_query))

    for expi in experiment_items:
        db["experiment_items"].insert_one(
            {
                "id_subject": ObjectId(exp_data.id_subject),
                "id_experiment": ObjectId(exp_data.id_experiment),
                "id_data_item": ObjectId(expi["item_id"]),
                "id_user": None,
                "observations": [],
                "device_quality": 0.0,
                "item_status": 0,
                "duration": 0.0,
                "img_url": expi["img_url"],
                "difficulty": expi["difficulty"],
            }
        )

    return JSONResponse(
        status_code=200,
        content={"message": "Se ha asignado correctamente el experimento"},
    )


def experiment_items_info_agg(
    id_subject, id_experiment, item_status=None, include_label=False
):
    agg_query = []

    agg_query.append(
        {
            "$match": {
                "$and": [
                    {"id_subject": {"$eq": ObjectId(id_subject)}},
                    {"id_experiment": {"$eq": ObjectId(id_experiment)}},
                ]
            }
        },
    )

    if item_status != None:
        agg_query.append({"$match": {"item_status": -1}})

    if include_label:
        agg_query += [
            {
                "$lookup": {
                    "from": "data_items",
                    "localField": "id_data_item",
                    "foreignField": "_id",
                    "as": "label",
                }
            },
            {"$set": {"label": {"$first": "$label"}}},
            {"$set": {"label": "$label.label"}},
        ]

    return agg_query


@subjects_router.get("/{id_subject}/experiment_items")
@service_decorator("subjects", True)
def get_experiment_items_from_subject(
    request: Request,
    id_subject: str,
    id_experiment: str,
    item_status: int = None,
    include_label: int = 0,
    db=None,
):

    auth_status = validate_request(request)
    if auth_status["status"] != 200:
        return JSONResponse(
            status_code=auth_status["status"], content={"error": auth_status["error"]}
        )
    elif "role" not in auth_status or auth_status["role"] != "admin":
        return JSONResponse(
            status_code=403,
            content={
                "error": "No cuenta con los privilegios necesarios para realizar la operacion"
            },
        )

    existing_subject = db["subjects"].find_one({"_id": ObjectId(id_subject)})

    if not existing_subject:
        return JSONResponse(
            status_code=404, content={"error": "El sujeto no se encuentra registrado"}
        )

    filter_query = experiment_items_info_agg(
        id_subject, id_experiment, item_status, include_label == 1
    )

    experiment_items = list(db["experiment_items"].aggregate(filter_query))

    number_items = len(experiment_items)

    experiment_items = [
        {
            **x,
            "_id": str(x["_id"]),
            "id_subject": str(x["id_subject"]),
            "id_experiment": str(x["id_experiment"]),
            "id_data_item": str(x["id_data_item"]),
            "id_user": str(x["id_user"]) if x["id_user"] else None,
        }
        for x in experiment_items
    ]

    return JSONResponse(
        status_code=200,
        content={
            "message": "Se han obtenido los datos",
            "total": number_items,
            "data": experiment_items,
        },
    )
