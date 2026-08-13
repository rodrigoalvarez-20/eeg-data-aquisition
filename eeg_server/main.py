import json
import shutil
import subprocess
import threading
from bson import ObjectId
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from starlette.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
import uvicorn
import os

from utils.decorator import service_decorator
from utils.common import get_server_config, get_eeg_server_config
from utils.eeg_acquisition import (
    start_cykit_server,
    stop_cykit_server,
    stop_acq_server,
    start_openvibe_acq_server,
    modify_openvibe_template,
)

from routes.users import users_router
from routes.experiments import experiments_router
from routes.subjects import subjects_router
from routes.patologies import cat_patologies_router

SERVER_CONFIG = get_server_config()
EEG_CONFIG = get_eeg_server_config()

global cykit_process
global acq_process
global recordings_map


"""
{ 
    "experiment_item_uuid": { 
        "exp_proc": Popen, 
        "exp_th": Thread,
        "status": 0|1|2, 
        "config_path": "path_to_config_file", 
        "output_path": "path_to_output_file" 
    } 
}
"""
recordings_map = {}

static_path = SERVER_CONFIG["static_dir"]

config_path = os.path.join(os.getcwd(), "config")

static_route = "/api/static"

if not os.path.isdir(static_path):
    raise FileNotFoundError(
        "La ruta definida de almacenamiento para datos no esta definida o no existe"
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    global cykit_process
    global acq_process
    # Start Cykit
    start_cykit_server(EEG_CONFIG)
    start_openvibe_acq_server(EEG_CONFIG)
    base_template_path = os.path.join(config_path, "escenario.xml")

    status = modify_openvibe_template(
        base_template_path,
        "Acquisition client",
        {
            "Acquisition server hostname": EEG_CONFIG["host"],
            "Acquisition server port": EEG_CONFIG["designer_port"],
        },
    )
    if not status:
        raise Exception("Ha ocurrido un error al configurar la template base")
    # Start Acquisition Server
    yield
    # Clean up the ML models and release the resources
    # cykit_process.terminate()
    # cykit_process.wait()
    stop_cykit_server()
    print("CyKit Terminated")
    stop_acq_server()
    print("OpenVibe Server Terminated")


app = FastAPI(title="EEG API", lifespan=lifespan)

# Handle the CORS from other URLS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static path for images and files
app.mount(
    static_route,
    StaticFiles(directory=os.path.join(static_path, "static")),
    name="static",
)

app.include_router(users_router, prefix="/api")
app.include_router(experiments_router, prefix="/api")
app.include_router(subjects_router, prefix="/api")
app.include_router(cat_patologies_router, prefix="/api")


@app.options("*")
def cors_handle():
    print("Options requested")
    response_headers = {"Access-Control-Allow-Origin": "*"}
    return JSONResponse(status_code=200, content={}, headers=response_headers)


@app.get("/api")
def start_route():
    return JSONResponse(status_code=200, content={"message": "Ok"})


def start_experiment_designer(openvibe_cmd, exp_item_id):
    global recordings_map
    try:
        exp_proc = subprocess.Popen(openvibe_cmd)
        # exp_proc.wait()
        recordings_map[exp_item_id]["exp_proc"] = exp_proc
    except Exception as ex:
        print("Ha ocurrido una excepcion al ejecutar Openvibe: {}".format(ex))


@service_decorator("subjects", True)
def prepare_experiment(id_experiment: str, id_subject: str, db=None):
    data_from_experiments = db["experiment_items"].find(
        {"id_subject": ObjectId(id_subject), "id_experiment": ObjectId(id_experiment), "item_status": 0}
    )
    if not data_from_experiments:
        return -1, "No se ha encontrado la informacion solicitada", None

    user_info = db["subjects"].find_one({"_id": ObjectId(id_subject)})
    # Nombre completo del sujeto
    user_name_parts = user_info["name"].split()  + user_info["lastname"].split()
    # Concatenacion del nombre utilizando "_" y en minusculas
    user_folder = "_".join([x.lower() for x in user_name_parts])
    # Folder base del sujeto
    base_subject_static_path = os.path.join(static_path, "static", user_folder)
    # Folder para almacenamiento de datos de EEG de los items del experimento
    experiment_subject_static_path = os.path.join(
        base_subject_static_path, id_experiment
    )
    # Aqui se van a guardar las configuraciones de los items del experimento seleccionado
    # TODO ver si es conveniente mover la carpeta de configs a la carpeta de experimento
    experiment_configs_route = os.path.join(base_subject_static_path, "configs")
    # Creacion de directorios
    os.makedirs(experiment_configs_route, exist_ok=True)
    os.makedirs(experiment_subject_static_path, exist_ok=True)
    # Copiar archivo base (escenario de Openvibe) a carpeta de perfil
    base_template_path = os.path.join(config_path, "escenario.xml")
    subject_template_path = os.path.join(base_subject_static_path, "escenario.xml")
    shutil.copy(base_template_path, subject_template_path)

    # Limpieza y preparacion de elementos del experimento
    data_from_experiments = [
        {
            **x,
            "full_url": "{}{}/data_items/{}".format(
                SERVER_CONFIG["public_url"], static_route, x["img_url"]
            ),
            "_id": str(x["_id"]),
            "id_subject": id_subject,
            "id_experiment": id_experiment,
            "id_data_item": str(x["id_data_item"]),
            "id_user": str(x["id_user"]) if x["id_user"] else None,
        }
        for x in data_from_experiments
    ]

    # Preload de configuraciones e hilos (openvibe designer) para unicamente inicarlos y detenerlos
    global recordings_map
    
    recordings_map = {}

    designer_path = EEG_CONFIG["openvibe_path"]
    designer_exec = os.path.join(designer_path, "openvibe-designer.exe")

    for exp in data_from_experiments:
        # 1. Crear el archivo de configuracion
        config_filename = exp["_id"] + ".xml"
        item_config_path = os.path.join(experiment_configs_route, config_filename)
        shutil.copy(subject_template_path, item_config_path)
        experiment_output_eeg_data_path = os.path.join(
            experiment_subject_static_path, config_filename.replace(".xml", ".csv")
        )
        exp_template_status = modify_openvibe_template(
            item_config_path,
            "CSV File Writer",
            {"Filename": experiment_output_eeg_data_path.replace("\\", "/")},
        )
        if not exp_template_status:
            return (
                -1,
                "Ha ocurrido un error al preparar los archivos de configuracion para el experimento",
                None,
            )

        # 2. Crear los procesos e hilos para cada item del experimento
        recording_info = recordings_map.get(exp["_id"])
        if recording_info:
            exp_process: subprocess.Popen = recording_info.get("exp_proc")
            if exp_process:
                exp_process.terminate()
                exp_process.wait()
        # Crear entrada de datos para el diccionario
        recordings_map[exp["_id"]] = {
            "exp_proc": None,
            "exp_th": None,
            "status": 0,
            "config_path": item_config_path,
            "output_path": experiment_output_eeg_data_path,
        }

        openvibe_cmd = "{} --invisible --play {}".format(
            designer_exec, item_config_path
        )
        
        print(openvibe_cmd)
        
        exp_th = threading.Thread(
            target=start_experiment_designer,
            args=(
                openvibe_cmd,
                exp["_id"],
            ),
        )

        recordings_map[exp["_id"]]["exp_th"] = exp_th

    return 1, data_from_experiments, base_subject_static_path


@service_decorator("subjects", True)
def fetch_item_from_queue(db=None):
    global recordings_map

    data_keys = list(recordings_map.keys())

    if len(data_keys) == 0:
        return -1, "No se han encontrado datos del experimento"

    first_item = data_keys[0]

    exp_info = db["experiment_items"].find_one({"_id": ObjectId(first_item)})

    if not exp_info:
        return -1, "No se ha encontrado informacion del item del experimento"

    fmt_exp_info = {
        **exp_info,
        "full_url": "{}{}/data_items/{}".format(
            SERVER_CONFIG["public_url"], static_route, exp_info["img_url"]
        ),
        "_id": str(exp_info["_id"]),
        "id_subject": str(exp_info["id_subject"]),
        "id_experiment": str(exp_info["id_experiment"]),
        "id_data_item": str(exp_info["id_data_item"]),
        "id_user": str(exp_info["id_user"]) if exp_info["id_user"] else None,
    }

    return 1, fmt_exp_info


def start_experiment_recording(id_experiment_item: str):
    global recordings_map
    exp_thread: threading.Thread = recordings_map[id_experiment_item]["exp_th"]
    exp_thread.start()
    recordings_map[id_experiment_item]["exp_th"] = exp_thread


@service_decorator("subjects", True)
def stop_experiment_recording(id_experiment_item: str, item_status: int = 1, db=None):
    global recordings_map
    exp_proc: subprocess.Popen = recordings_map[id_experiment_item]["exp_proc"]
    exp_proc.terminate()
    exp_proc.wait()

    # Una vez terminada la grabacion, eliminar elemento del mapa y actualizar item de DB
    if item_status is None:
        item_status = -2
    db["experiment_items"].update_one(
        {"_id": ObjectId(id_experiment_item)}, {"$set": {"item_status": item_status}}
    )

    rec_element = recordings_map[id_experiment_item]
    os.remove(rec_element["config_path"])
    del recordings_map[id_experiment_item]


@app.websocket("/ws/experiment/{id_experiment}/{id_subject}")
@service_decorator("subjects", True)
async def experiment_websocket(
    id_experiment: str, id_subject: str, ws: WebSocket, db=None
):
    await ws.accept()
    try:
        while True:
            experiment_info = await ws.receive_text()
            experiment_info = json.loads(experiment_info)
            operation = experiment_info.get("op")
            if operation == None:
                print("Campo [op] no encontrado")
                await ws.send_denial_response(
                    JSONResponse(
                        status_code=400,
                        content={"status": -1, "message": "Operacion no especificada"},
                    )
                )
            match operation.lower():
                case "prepare":
                    # Preparar o crear todos los datos necesarios del experimento
                    exp_status, prep_data, _ = prepare_experiment(
                        id_experiment, id_subject
                    )
                    if not exp_status:
                        await ws.send_denial_response(
                            JSONResponse(
                                status_code=500,
                                content={"status": -1, "message": prep_data},
                            )
                        )
                    await ws.send_json({"status": 1, "data": prep_data})
                case "fetch":
                    status, last_item = fetch_item_from_queue()
                    if not status:
                        await ws.send_json({"status": -1, "message": last_item})

                    await ws.send_json({"status": 1, "data": last_item})
                case "start":
                    experiment_item_id = experiment_info.get("item_id")
                    start_experiment_recording(experiment_item_id)
                    await ws.send_json(
                        {"status": 1, "message": "Se ha iniciado la grabacion"}
                    )
                case "stop":
                    experiment_item_id = experiment_info.get("item_id")
                    item_status = experiment_info.get("status")
                    item_type = experiment_info.get("item_type")

                    if not item_type and not experiment_item_id:
                        await ws.send_json(
                            {
                                "status": -1,
                                "message": "Los campos [item_id, item_type] son invalidos",
                            }
                        )

                    if experiment_item_id:
                        stop_experiment_recording(experiment_item_id, item_status)
                        await ws.send_json(
                            {"status": 1, "message": "Se ha detenido la grabacion"}
                        )
                    elif not experiment_item_id and item_type and item_type == "first":
                        status, last_item = fetch_item_from_queue()
                        if not status:
                            await ws.send_json({"status": -1, "message": last_item})
                        stop_experiment_recording(last_item["_id"], item_status)
                        await ws.send_json(
                            {"status": 1, "message": "Se ha detenido la grabacion"}
                        )
                    else:
                        await ws.send_json(
                            {
                                "status": -2,
                                "message": "Ha ocurrido un error en la sincronizacion de datos",
                            }
                        )

    except WebSocketDisconnect:
        print("Socket {} disconnected".format(ws.client))
    except Exception as ex:
        print(ex)


if __name__ == "__main__":
    server_port = int(SERVER_CONFIG["port"]) if SERVER_CONFIG["port"] else 5000
    uvicorn.run(app, host=SERVER_CONFIG["host"], port=server_port)
