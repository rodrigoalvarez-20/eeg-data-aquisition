from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from datetime import datetime
from bson.objectid import ObjectId

## Custom imports
from models.user import LoginUserModel, RegisterUserModel, UpdateCreateUserModel
from utils.auth import generate_login_token, validate_request
from utils.common import dec_rsa_front
from utils.decorator import service_decorator

users_router = APIRouter(prefix="/users")


@users_router.get("/")
@service_decorator("users")
def list_users(
    request: Request, limit: int = 100, page: int = 0, show_deleted: int = 0, db=None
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
    
    filter_query = (
        {
            "$and": [
                {"_id": {"$ne": ObjectId(auth_status["id"])}},
                {"status": {"$ne": 0}},
            ]
        }
        if not show_deleted
        else {"_id": {"$ne": ObjectId(auth_status["id"])}}
    )

    available_users = list(
        db.find(filter_query, {"password": 0}).limit(limit).skip(limit * page)
    )

    available_users = [{**x, "_id": str(x["_id"])} for x in available_users]

    total_users = db.count_documents(filter_query)

    users_response = {
        "message": "Se han obtenido los usuarios de la aplicacion",
        "total": total_users,
        "users": available_users,
    }

    return JSONResponse(status_code=200, content=users_response)


@users_router.post("/register")
@service_decorator("users")
def register_user(user_data: RegisterUserModel, request: Request, db=None):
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

    print("Iniciando registro del usuario: {}".format(user_data.email))

    response_headers = {"Access-Control-Allow-Origin": "*"}

    if db.find_one({"email": user_data.email}):
        print("El usuario {} ya se encuentra registrado".format(user_data.email))
        return JSONResponse(
            status_code=400,
            content={"error": "El usuario ya se encuentra registrado"},
            headers=response_headers,
        )

    created_user_json = user_data.model_dump()

    created_user_json["createdDate"] = datetime.now().isoformat()
    #created_user_json["profilePic"] = "default.png"
    created_user_json["password"] = dec_rsa_front(created_user_json["password"])

    try:
        inserted_user = db.insert_one(created_user_json)

        if not inserted_user.inserted_id:
            raise Exception("Usuario no insertado")

        print("Se ha registrado correctamente el usuario: {}".format(user_data.email))

        # Generar token
        login_token = generate_login_token(
            str(inserted_user.inserted_id), user_data.email, user_data.role
        )
        # Regresar info + Token
        del created_user_json["_id"]
        del created_user_json["password"]
        created_user_json["token"] = login_token
        return JSONResponse(
            status_code=201,
            content={
                "message": "Se ha registrado correctamente el usuario",
                "user": created_user_json,
            },
            headers=response_headers,
        )

    except Exception as ex:
        print(
            "Ha ocurrido un error al tratar de registrar el usuario: {} - {}".format(
                user_data.email, str(ex)
            )
        )
        return JSONResponse(
            status_code=500,
            content={
                "error": "Ha ocurrido un error al registrar el usuario, por favor intente de nuevo."
            },
            headers=response_headers,
        )


@users_router.post("/update")
@service_decorator("users")
def update_or_create_user(user_data: UpdateCreateUserModel, request: Request, db=None):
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
    #print(user_data)
    if not user_data.id:
        # Registrar usuario
        register_data = RegisterUserModel(
            nombre=user_data.nombre,
            email=user_data.email,
            password=user_data.password,
            role=user_data.role,
            status=user_data.status,
        )
        return register_user(register_data, request, db=db)

    if not len(user_data.nombre.strip()) or not len(user_data.email.strip()):
        return JSONResponse(
            status_code=500,
            content={"error": "'Name' and 'Email' fields can't be blank"},
        )

    possible_user = db.find_one({"email": user_data.email})

    if (
        user_data.id != str(possible_user["_id"])
        and user_data.email == possible_user["email"]
    ):
        return JSONResponse(status_code=500, content={"error": "Email already taken"})

    update_user_pwd = user_data.password != None
    update_params = {
        "nombre": user_data.nombre,
        "email": user_data.email,
        "status": user_data.status,
        "role": user_data.role,
    }

    if update_user_pwd:
        update_params["password"] = dec_rsa_front(user_data.password)

    updated_user = db.find_one_and_update(
        {"_id": ObjectId(user_data.id)}, {"$set": update_params}
    )

    if not updated_user:
        return JSONResponse(status_code=404, content={"error": "User not found"})
    else:
        return JSONResponse(
            status_code=200, content={"message": "User updated succesfully"}
        )


@users_router.post("/login")
@service_decorator("users")
def login_user(user_data: LoginUserModel, db=None):
    print("Iniciando login del usuario: {}".format(user_data.email))
    user_in_db = db.find_one({"email": user_data.email})
    response_headers = {"Access-Control-Allow-Origin": "*"}

    if not user_in_db:
        print("El usuario {} no se encuentra registrado".format(user_data.email))
        return JSONResponse(
            status_code=404,
            content={"error": "El usuario no se encuentra registrado"},
            headers=response_headers,
        )

    dec_pwd = dec_rsa_front(user_data.password)

    if dec_pwd != user_in_db["password"]:
        print("Las contraseñas no coinciden. Usuario {}".format(user_data.email))
        return JSONResponse(
            status_code=400,
            content={"error": "Las credenciales son incorrectas"},
            headers=response_headers,
        )

    print("Inicio de sesion correcto del usuario: {}".format(user_data.email))

    # Generar token
    login_token = generate_login_token(
        str(user_in_db["_id"]), user_data.email, user_in_db["role"]
    )
    # Regresar info + Token
    del user_in_db["_id"]
    del user_in_db["password"]
    user_in_db["token"] = login_token
    return JSONResponse(
        status_code=200,
        content={"message": "Inicio de sesion correcto", "user": user_in_db},
        headers=response_headers,
    )


@users_router.post("/validate_session")
@service_decorator("users")
def validate_session_token(request: Request, db=None):
    auth_status = validate_request(request)
    if auth_status["status"] != 200:
        return JSONResponse(
            status_code=auth_status["status"], content={"error": auth_status["error"]}
        )

    print("Validando sesion del usuario: {}".format(auth_status["email"]))

    response_headers = {"Access-Control-Allow-Origin": "*"}

    user_in_db = db.find_one({"email": auth_status["email"]}, {"_id": 0, "password": 0})

    if not user_in_db:
        return JSONResponse(
            status_code=404,
            content={"error": "El usuario no se encuentra registrado"},
            headers=response_headers,
        )
    elif user_in_db["status"] != 1:
        return JSONResponse(
            status_code=403,
            content={"error": "El usuario se encuentra desactivado"},
            headers=response_headers,
        )

    return JSONResponse(
        status_code=200,
        content={"message": "Sesion valida", "user": user_in_db},
        headers=response_headers,
    )