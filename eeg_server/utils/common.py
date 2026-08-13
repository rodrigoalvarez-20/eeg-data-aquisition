from configparser import ConfigParser
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.asymmetric.types import PrivateKeyTypes
from Crypto.Cipher import PKCS1_OAEP
from Crypto.PublicKey import RSA
from Crypto.Hash import SHA256
from base64 import b64decode, b64encode
import hashlib
import os

cfg_reader = ConfigParser()


def load_config_file():
    cfg_reader.read(os.path.join(os.getcwd(), "eeg.cfg"))
    if not cfg_reader:
        raise Exception(
            "Ha ocurrido un error al leer el archivo de configuracion del servidor"
        )


def get_mongo_credentials():

    load_config_file()

    if not cfg_reader.has_section("mongo"):
        raise Exception(
            "No se ha encontrado la seccion [mongo] dentro del archivo de configuracion"
        )
    mongo_keys = ["db_host", "db_port", "db_user", "db_pwd", "db_schema"]
    mongo_config = {}
    for k in mongo_keys:
        mongo_config[k] = cfg_reader.get("mongo", k)
    return mongo_config


def get_eeg_server_config():
    load_config_file()
    if not cfg_reader.has_section("eeg"):
        raise Exception(
            "No se ha encontrado la seccion [eeg] dentro del archivo de configuracion"
        )
    eeg_keys = [
        "host",
        "port",
        "openvibe_path",
        "cykit_path",
        "cykit_device_version",
        "cykit_params",
        "lab_file",
        "designer_port",
    ]
    eeg_config = {}
    for k in eeg_keys:
        eeg_config[k] = cfg_reader.get("eeg", k)
    return eeg_config


def get_server_config():
    load_config_file()
    if not cfg_reader.has_section("server"):
        raise Exception(
            "No se ha encontrado la seccion [server] dentro del archivo de configuracion"
        )
    server_keys = ["host", "keys_dir", "static_dir", "port", "public_url"]
    server_config = {}
    for k in server_keys:
        server_config[k] = cfg_reader.get("server", k)
    return server_config


def load_private_key():
    KEYS_DIR = get_server_config()["keys_dir"]
    with open(os.path.join(KEYS_DIR, "service_priv.pem"), "rb") as key_file:
        private_key = serialization.load_pem_private_key(
            key_file.read(),
            password=None,
        )
    
    return private_key


def get_raw_private_key(private_key: PrivateKeyTypes):
    return private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.TraditionalOpenSSL,
        encryption_algorithm=serialization.NoEncryption()
    )


def get_raw_public_key(private_key: PrivateKeyTypes):
    return private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.PKCS1
    )

def cipher_rsa(raw_text):
    pub_key = load_private_key().public_key()
    return pub_key.encrypt(
        raw_text.encode(), 
        padding.OAEP(
            mgf=padding.MGF1(algorithm=hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=None
        )
    ).hex()

    
def decipher_rsa(enc_hex_text):
    return load_private_key().decrypt(
        bytes.fromhex(enc_hex_text),
        padding.OAEP(
            mgf=padding.MGF1(algorithm=hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=None
        )
    ).decode()


def hash_data(raw_data):
    return hashlib.sha256(raw_data.encode()).hexdigest()


def cipher_rsa_front(raw_text: str):
    KEYS_DIR = get_server_config()["keys_dir"]
    public_file = os.path.join(KEYS_DIR, "service_public.pem")
    pub_key = RSA.importKey(open(public_file).read())
    oaep_ciph = PKCS1_OAEP.new(pub_key, hashAlgo=SHA256)
    ciphertext = oaep_ciph.encrypt(raw_text.encode())
    return ciphertext
    

def dec_rsa_front(enc_data):
    KEYS_DIR = get_server_config()["keys_dir"]
    private_file = os.path.join(KEYS_DIR, "service_priv.pem")
    private_key = RSA.import_key(open(private_file).read())
    rsa_key = PKCS1_OAEP.new(private_key, hashAlgo=SHA256)
    input_data = b64decode(enc_data) if isinstance(enc_data, str) else enc_data
    return rsa_key.decrypt(input_data).decode()



if __name__ == "__main__":
    TEST = "METALLICa0125$."
    hash_pwd = hash_data(TEST)
    #enc_data = cipher_rsa_front(hash_pwd)
    print(hash_pwd)
    #print("Bytes data: {}".format(enc_data))
    #dec_data = dec_rsa_front(enc_data)
    #print("Decipher Data: {}".format(dec_data))
    #b64_data = b64encode(enc_data).decode()
    #print("String B64: {}".format(b64_data))
    #print(dec_rsa_front(b64_data))
