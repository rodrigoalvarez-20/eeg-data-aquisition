from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from bson.objectid import ObjectId

## Custom imports
from models.patology import NewPatologyItem
from utils.auth import validate_request
from utils.decorator import service_decorator

cat_patologies_router = APIRouter(prefix="/patologies")


@cat_patologies_router.get("/")
@service_decorator("cat_patologies")
def list_patologies(request: Request, limit: int = 100, page: int = 1, db=None):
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

    page -= 1
    page = max(0, page)
    limit = max(0, limit)
    
    print(page, limit)

    available_pats = list(db.find({}).limit(limit).skip(limit * page))
    
    print(available_pats)

    available_pats = [{**x, "_id": str(x["_id"])} for x in available_pats]

    total_pats = db.count_documents({})

    pats_response = {
        "message": "Se han obtenido los datos del catalogo de patologias",
        "total": total_pats,
        "patologies": available_pats,
    }

    return JSONResponse(status_code=200, content=pats_response)


@cat_patologies_router.post("/new")
@service_decorator("cat_patologies")
def create_new_patology(patology_data: NewPatologyItem, request: Request, db=None):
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

    existing_pat = db.find_one({"numeric_id": patology_data.numeric_id})

    if existing_pat:
        return JSONResponse(
            status_code=400,
            content={"error": "El id numerico ya se encuentra asignado"},
        )

    inserted_pat = db.insert_one(
        {"label": patology_data.label, "numeric_id": patology_data.numeric_id}
    )

    if not inserted_pat or not inserted_pat.inserted_id:
        return JSONResponse(
            status_code=500,
            content={"error": "Ha ocurrido un error al insertar el registro"},
        )

    pat_info = patology_data.model_dump()
    pat_info["_id"] = str(inserted_pat.inserted_id)

    return JSONResponse(
        status_code=201,
        content={
            "message": "Se ha creado correctamente el registro",
            "patology": pat_info,
        },
    )
