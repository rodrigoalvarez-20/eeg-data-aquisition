from typing import Annotated
from uuid import uuid4
from fastapi import APIRouter, Request, Form, UploadFile
from fastapi.responses import JSONResponse
from datetime import datetime
from bson.objectid import ObjectId
import os

## Custom imports
from models.experiment import NewExperiment
from models.experiment_item import NewExperimentItem
from models.data_item import NewExperimentItem
from utils.auth import validate_request
from utils.decorator import service_decorator
from utils.common import get_server_config

experiments_router = APIRouter(prefix="/experiments")

SERVER_CONFIG = get_server_config()

static_path = SERVER_CONFIG["static_dir"]

data_items_folder = os.path.join(static_path, "static", "data_items")

os.makedirs(data_items_folder, exist_ok=True)


# TODO Agregar filtros de busqueda
@experiments_router.get("/data_items")
@service_decorator("data_items")
def list_experiments_data_items(request: Request, limit=100, page=1, db=None):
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

    # filter_query = (
    #    {
    #        "$and": [
    #            {"_id": {"$ne": ObjectId(auth_status["id"])}},
    #            {"status": {"$ne": 0}},
    #        ]
    #    }
    #    if not show_deleted
    #    else {"_id": {"$ne": ObjectId(auth_status["id"])}}
    # )

    available_data_items = [
        {**x, "_id": str(x["_id"])}
        for x in list(db.find({}).limit(limit).skip(limit * (max(0, page - 1))))
    ]

    return JSONResponse(
        status_code=200,
        content={
            "message": "Se han obtenido correctamente los elementos",
            "items": available_data_items,
        },
    )


@experiments_router.post("/data_items/new")
@service_decorator("data_items")
def create_new_data_item(
    request: Request,
    item_image: UploadFile,
    label: Annotated[str, Form()],
    difficulty: Annotated[int, Form()],
    language: Annotated[str, Form()],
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

    data_item_info = {
        "label": label,
        "difficulty_level": difficulty,
        "language": language,
    }

    image_filetype = item_image.content_type
    item_image.file.seek(0)

    save_filename = uuid4().hex[:12] + ".{}".format(
        image_filetype.split("/")[-1].lower()
    )

    image_path = os.path.join(data_items_folder, save_filename)
    with open(image_path, "wb") as f:
        f.write(item_image.file.read())

    data_item_info["image_url"] = save_filename

    inserted_data = db.insert_one(data_item_info)

    if not inserted_data.inserted_id:
        return JSONResponse(
            status_code=500,
            content={"error": "Ha ocurrido un error al guardar el registro"},
        )

    data_item_info["_id"] = str(inserted_data.inserted_id)

    return JSONResponse(
        status_code=201,
        content={
            "message": "Se ha creado correctamente el item",
            "data": data_item_info,
        },
    )


@experiments_router.get("/")
@service_decorator("experiments")
def list_experiments(request: Request, limit=100, page=1, db=None):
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

    available_experiments = [
        {**x, "_id": str(x["_id"])}
        for x in list(db.find({}).limit(limit).skip(limit * (max(0, page - 1))))
    ]

    return JSONResponse(
        status_code=200,
        content={
            "message": "Se han obtenido correctamente los experimentos",
            "experiments": available_experiments,
        },
    )
    
    
@experiments_router.post("/new")
@service_decorator("experiments")
def create_new_experiment(request: Request, experiment_data: NewExperiment, db=None):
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

    
    ## TODO Agregar validacion por items individuales del experimento
    
    exp_data = experiment_data.model_dump()
    exp_data["date_created"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    exp_data["total_items"] = len(experiment_data.items)
    
    created_experiment = db.insert_one(exp_data)
    
    if not created_experiment.inserted_id:
        return JSONResponse(status_code=500, content={ "error": "Ha ocurrido un error al crear el experimento" })
    
    
    exp_data["_id"] = str(created_experiment.inserted_id)
    
    return JSONResponse(
        status_code=200,
        content={
            "message": "Se ha creado correctamente el experimento",
            "info": exp_data,
        },
    )
