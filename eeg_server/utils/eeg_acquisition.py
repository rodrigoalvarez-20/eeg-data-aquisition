import xml.etree.ElementTree as ET
from datetime import datetime
import os
import subprocess
import threading
import sys
import io

# sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
# sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8")

global cykit_proc
global acq_server_proc


def log_output_cykit(pipe):
    log_file = os.path.join(os.getcwd(), "logs", "cykit.log")
    with open(log_file, "a+", encoding="utf-8") as logfile:
        for line in iter(pipe.readline, ""):
            if line:
                # print(line + "\n")
                fmt_line = "[CYKIT] {} == {}\n".format(
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"), line.strip()
                )
                logfile.write(fmt_line)
    pipe.close()


def log_output_acq_server(pipe):
    log_file = os.path.join(os.getcwd(), "logs", "openvibe-server.log")
    with open(log_file, "a+", encoding="utf-8") as logfile:
        for line in iter(pipe.readline, ""):
            if line:
                fmt_line = "[OPENVIBE_SERVER] {} == {}\n".format(
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"), line.strip()
                )
                logfile.write(fmt_line)
    pipe.close()


def run_cykit_process(cmd, custom_path=None, python_env=None):
    try:
        global cykit_proc
        cykit_proc = subprocess.Popen(
            cmd,
            cwd=custom_path,
            # stdout=log_output_cykit,
            # stderr=log_output_cykit,
            text=True,
            encoding="utf-8",
            errors="ignore",
            env=python_env,
        )
    except Exception as ex:
        print("Ha ocurrido un error al ejecutar el proceso de CYKIT | {}".format(ex))
        sys.exit(-1)


def run_acq_server(cmd, custom_path=None, python_env=None):
    try:
        global acq_server_proc
        acq_server_proc = subprocess.Popen(
            cmd,
            cwd=custom_path,
            # stdout=log_output_cykit,
            # stderr=log_output_cykit,
            text=True,
            encoding="utf-8",
            errors="ignore",
            env=python_env,
        )
    except Exception as ex:
        print(
            "Ha ocurrido un error al ejecutar el proceso de Openvibe Acquisition Server | {}".format(
                ex
            )
        )
        sys.exit(-1)


def start_cykit_server(cykit_config: dict):
    cykit_host = cykit_config["host"]
    cykit_port = cykit_config["port"]
    cykit_path = cykit_config["cykit_path"]
    cykit_dev_ver = cykit_config["cykit_device_version"]
    cykit_params = cykit_config["cykit_params"]
    global cykit_proc
    if not os.path.isdir(cykit_path):
        raise Exception("La ruta de CyKit no existe")

    cykit_exec = os.path.join(cykit_path, "CyKIT.py")

    try:
        cykit_command = "python -u {} {} {} {} {}".format(
            cykit_exec, cykit_host, cykit_port, cykit_dev_ver, cykit_params
        )
        # esto es para que la salida del proceso se codifique en utf-8 y poder verla en el cuadro de estado
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        # hilo para recibir la salida del proceso
        th_cykit = threading.Thread(
            target=run_cykit_process,
            args=(
                cykit_command,
                cykit_path,
                env,
            ),
        )
        # th_cykit.daemon = True
        th_cykit.start()
        # return cykit_proc
    except Exception as ex:
        print(
            "Ha ocurrido una excepcion al iniciar el servicio de CyKit: {}".format(ex)
        )
        sys.exit(-1)


def stop_cykit_server():
    global cykit_proc
    if cykit_proc:
        cykit_proc.terminate()
        cykit_proc.wait()
    return True

def stop_acq_server():
    global acq_server_proc
    if acq_server_proc:
        acq_server_proc.terminate()
        acq_server_proc.wait()
    return True

def start_openvibe_acq_server(acq_config: dict):
    cykit_host = acq_config["host"]
    cykit_port = acq_config["port"]
    openvibe_path = acq_config["openvibe_path"]
    designer_port = acq_config["designer_port"]

    if not os.path.isdir(openvibe_path):
        raise Exception("La ruta de OpenVibe Server Acquisition no existe")

    acq_server_exec = os.path.join(openvibe_path, "openvibe-acquisition-server.exe")

    try:
        acq_server_cmd = acq_server_exec

        if cykit_host:
            acq_server_cmd += " --define AcquisitionServer_Driver_GenericRawTelnetReader_HostName {}".format(
                cykit_host
            )
        if cykit_port:
            acq_server_cmd += " --define AcquisitionServer_Driver_GenericRawTelnetReader_HostPort {}".format(
                cykit_port
            )
        if designer_port:
            acq_server_cmd += (
                " --define AcquisitionServer_LastConnectionPort {}".format(
                    designer_port
                )
            )

        # esto es para que la salida del proceso se codifique en utf-8 y poder verla en el cuadro de estado
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        th_acq = threading.Thread(
            target=run_acq_server,
            args=(
                acq_server_cmd,
                openvibe_path,
                env,
            ),
        )
        # th_acq.daemon = True
        th_acq.start()
    except Exception as ex:
        print(
            "Ha ocurrido una excepcion al iniciar el servicio de OpenVibe Server: {}".format(
                ex
            )
        )
        sys.exit(-1)


def modify_openvibe_template(template_file: str, box_name: str, modifications: dict):
    if not os.path.isfile(template_file):
        raise Exception("No se ha encontrado la template base del escenario")
    try:
        xml_data = ET.parse(template_file)
        xml_root = xml_data.getroot()
        for box in xml_root.findall(".//Box"):
            xml_box = box.find("Name")
            if xml_box.text == box_name:
                # Iterar sobre los elementos de settings
                for setting in box.find("Settings").findall("Setting"):
                    setting_name = setting.find("Name").text
                    if setting_name in modifications.keys():
                        setting.find("Value").text = modifications[setting_name]
            xml_data.write(template_file)
        return True
    except Exception as ex:
        print(ex)
        return False
