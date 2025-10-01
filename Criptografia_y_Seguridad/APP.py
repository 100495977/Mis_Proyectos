import re
import json
import hmac
import random
import smtplib
import datetime
from hashlib import pbkdf2_hmac, sha256
from base64 import urlsafe_b64encode, urlsafe_b64decode
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from Crypto.Cipher import ChaCha20
from cryptography.hazmat.primitives.serialization import load_pem_private_key, Encoding
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization
from cryptography.x509 import (
    CertificateBuilder, Name, NameOID, random_serial_number, BasicConstraints
)
from cryptography.hazmat.primitives.asymmetric.padding import PKCS1v15
from cryptography import x509
from cryptography.hazmat.primitives import hashes
from Crypto.PublicKey import RSA
from Crypto.Cipher import PKCS1_OAEP
from Crypto.Hash import SHA256
from Crypto.Signature import pkcs1_15
from dotenv import load_dotenv
import os

# Generar una clave

# Guardar la clave en el archivo .env

load_dotenv()

USER_DATA_FILE = 'usuarios.json'

EMAIL_ADDRESS = os.getenv('EMAIL_ADDRESS')
EMAIL_PASSWORD = os.getenv('EMAIL_PASSWORD')
HMAC_SECRETO = os.getenv('HMAC_SECRETO')
key = urlsafe_b64decode(os.getenv("CHACHA20_KEY"))
nonce = urlsafe_b64decode(os.getenv("CHACHA20_NONCE"))

if not EMAIL_ADDRESS or not EMAIL_PASSWORD or not HMAC_SECRETO:
    raise ValueError("Las variables de entorno EMAIL_ADDRESS, EMAIL_PASSWORD y HMAC_SECRETO deben estar definidas.")

HMAC_SECRETO = HMAC_SECRETO.encode()

attempts = {}

def generar_ca():
    private_key_ca = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
    )

    # Exportar la clave privada como bytes (formato PEM)
    private_key_pem = private_key_ca.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption()
    )

    subject = issuer = Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "ES"),
        x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, "Madrid"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "AppCripto"),
        x509.NameAttribute(NameOID.COMMON_NAME, "AppCripto CA"),
    ])
    certificado = CertificateBuilder() \
        .subject_name(subject) \
        .issuer_name(issuer) \
        .public_key(private_key_ca.public_key()) \
        .serial_number(random_serial_number()) \
        .not_valid_before(datetime.datetime.utcnow()) \
        .not_valid_after(datetime.datetime.utcnow() + datetime.timedelta(days=365)) \
        .add_extension(BasicConstraints(ca=True, path_length=None), critical=True) \
        .sign(private_key_ca, hashes.SHA256())


    cert_pem = certificado.public_bytes(Encoding.PEM)
    with open("ca_cert.pem", "wb") as priv_file:
        priv_file.write(cert_pem)
    os.chmod("ca_cert.pem", 0o600) # Restringir permisos de lectura
    print(f"Certificado ca generado y guardado")
    with open("ca_private_key.pem", "wb") as priv_file:
        priv_file.write(private_key_pem)
    os.chmod("ca_private_key.pem", 0o600)  # Restringir permisos de lectura

    return cert_pem, private_key_pem

def emitir_certificado(username, user_public_key_path, ca_cert_path, ca_private_key_path):
    # Cargar la clave pública del usuario
    with open(user_public_key_path, "rb") as pub_file:
        user_public_key = serialization.load_pem_public_key(pub_file.read())

    # Cargar el certificado y la clave privada de la CA
    with open(ca_cert_path, "rb") as cert_file:
        ca_cert = x509.load_pem_x509_certificate(cert_file.read())
    with open(ca_private_key_path, "rb") as priv_file:
        ca_private_key = load_pem_private_key(priv_file.read(), password=None)

    # Construir el certificado
    subject = Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "ES"),
        x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, "Madrid"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, f"{username} Organization"),
        x509.NameAttribute(NameOID.COMMON_NAME, f"{username} Certificate"),
    ])

    issuer = ca_cert.subject

    certificado_usuario = CertificateBuilder() \
        .subject_name(subject) \
        .issuer_name(issuer) \
        .public_key(user_public_key) \
        .serial_number(random_serial_number()) \
        .not_valid_before(datetime.datetime.utcnow()) \
        .not_valid_after(datetime.datetime.utcnow() + datetime.timedelta(days=365)) \
        .add_extension(BasicConstraints(ca=False, path_length=None), critical=True) \
        .sign(ca_private_key, hashes.SHA256())

    # Guardar el certificado en un archivo
    cert_pem = certificado_usuario.public_bytes(Encoding.PEM)
    cert_filename = f"{username}_certificate.pem"
    with open(cert_filename, "wb") as cert_file:
        cert_file.write(cert_pem)
    os.chmod(cert_filename, 0o600)  # Restringir permisos de lectura
    print(f"Certificado emitido para {username} y guardado en {cert_filename}")

def validar_certificado(user_cert_pem_path, ca_cert_pem_path):
    """
    Valida que un certificado de usuario fue emitido por la CA.

    :param user_cert_pem: Certificado del usuario en formato PEM.
    :param ca_cert_pem: Certificado raíz de la CA en formato PEM.
    :return: True si el certificado es válido, False en caso contrario.
    """
    try:
        # Validar entradas
        if not user_cert_pem_path or not ca_cert_pem_path:
            raise ValueError("Certificados proporcionados están vacíos o no son válidos.")

        # Cargar certificados
        with open(user_cert_pem_path, "rb") as cert_file:
            cert_data = cert_file.read()
            user_cert = x509.load_pem_x509_certificate(cert_data)
        with open(ca_cert_pem_path, "rb") as ca_cert_file:
            ca_cert_data = ca_cert_file.read()
            ca_cert = x509.load_pem_x509_certificate(ca_cert_data)

        # Verificar la firma
        ca_cert.public_key().verify(
            user_cert.signature,
            user_cert.tbs_certificate_bytes,
            PKCS1v15(),
            user_cert.signature_hash_algorithm
        )
        print(f"DEBUG: Certificado válido. Algoritmo de firma: {user_cert.signature_hash_algorithm}")
        return True
    except ValueError as ve:
        print(f"DEBUG: Error de entrada - {ve}")
        return False
    except Exception as e:
        print(f"DEBUG: Error al validar certificado - {e}")
        return False

def generar_hmac(data):
    return hmac.new(HMAC_SECRETO, data.encode(), 'sha256').hexdigest()

def validar_dni(dni):
    letras = "TRWAGMYFPDXBNJZSQVHLCKE"
    match = re.match(r'^(\d{8})([A-Z])$', dni)
    
    if not match:
        return "El DNI debe contener 8 números seguidos de una letra."
    numero, letra = match.groups()
    if letras[int(numero) % 23] != letra:
        return "La letra del DNI no es correcta."
    return True

def load_users():
    if os.path.exists(USER_DATA_FILE):
        with open(USER_DATA_FILE, 'r') as file:
            return json.load(file)
    return {}

def save_users(users):
    with open(USER_DATA_FILE, 'w') as file:
        json.dump(users, file, indent=4)

def generar_hash_contrasena(password, salt=None):
    if not salt:
        salt = os.urandom(16)
    hashed_password = pbkdf2_hmac('sha256', password.encode(), salt, 100000, dklen=32)
    return urlsafe_b64encode(hashed_password), salt

def verificar_contrasena(password, hashed_password, salt):
    hashed_password_check = pbkdf2_hmac('sha256', password.encode(), salt, 100000, dklen=32)
    return hashed_password == urlsafe_b64encode(hashed_password_check)

def validar_contrasena(password):
    if len(password) < 12 or not re.search(r'[A-Z]', password) or not re.search(r'[0-9]', password) or not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
        print("La contraseña debe tener al menos 12 caracteres, una mayúscula, un número y un símbolo especial.")
        return False
    return True

def firmar_datos(data, private_key_path):
    with open(private_key_path, "rb") as file:
        private_key = file.read()
    rsa_key = RSA.import_key(private_key)
    h = SHA256.new(data.encode())
    firma = pkcs1_15.new(rsa_key).sign(h)
    return urlsafe_b64encode(firma).decode('utf-8')

def verificar_firma(data, firma, public_key_path):
    with open(public_key_path, "rb") as file:
        public_key = file.read()
    rsa_key = RSA.import_key(public_key)
    h = SHA256.new(data.encode())
    firma = urlsafe_b64decode(firma)
    try:
        pkcs1_15.new(rsa_key).verify(h, firma)
        print("Firma verificada correctamente.")
        return True
    except (ValueError, TypeError):
        print("La firma no es válida.")
        return False


def generar_claves_paciente(username):
    # Generar la clave privada RSA
    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048
    )

    # Exportar la clave privada a formato PEM
    private_key_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption()
    )

    # Exportar la clave pública a formato PEM
    public_key_pem = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    )

    # Guardar las claves en archivos
    with open(f"{username}_private_key.pem", "wb") as priv_file:
        priv_file.write(private_key_pem)
    with open(f"{username}_public_key.pem", "wb") as pub_file:
        pub_file.write(public_key_pem)

    # Restringir permisos de lectura en la clave privada
    os.chmod(f"{username}_private_key.pem", 0o600)
    print(f"Claves para el paciente {username} generadas y almacenadas.")


def generar_claves_medico(username):
    # Generar la clave privada RSA
    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048
    )

    # Exportar la clave privada a formato PEM
    private_key_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption()
    )

    # Exportar la clave pública a formato PEM
    public_key_pem = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    )

    # Guardar las claves en archivos
    with open(f"{username}_private_key_medico.pem", "wb") as priv_file:
        priv_file.write(private_key_pem)
    with open(f"{username}_public_key_medico.pem", "wb") as pub_file:
        pub_file.write(public_key_pem)

    # Restringir permisos de lectura en la clave privada
    os.chmod(f"{username}_private_key_medico.pem", 0o600)
    print(f"Claves para el médico {username} generadas y almacenadas.")


def registrar_usuario(dni, username, password, rol, correo):
    dni_valido = validar_dni(dni)
    if dni_valido is not True:
        print(dni_valido)
        return

    if not validar_contrasena(password):
        return

    users = load_users()
    if username in users:
        print("Error: El usuario ya existe.")
        return

    hashed_password, salt = generar_hash_contrasena(password)
    correo_hash = sha256(correo.encode()).hexdigest()
    user_data = {
        'dni': dni,
        'password': hashed_password.decode('utf-8'),
        'salt': urlsafe_b64encode(salt).decode('utf-8'),
        'rol': rol,
        'correo_hash': correo_hash
    }
    users[username] = user_data
    save_users(users)
    if rol == "paciente":
        generar_claves_paciente(username)
        user_public_key_path = f"{username}_public_key.pem"
    elif rol == "medico":
        generar_claves_medico(username)
        user_public_key_path = f"{username}_public_key_medico.pem"
    print("Usuario registrado con éxito.")

    ca_cert_path = "ca_cert.pem"
    ca_private_key_path = "ca_private_key.pem"

    # Emitir el certificado para el usuario
    emitir_certificado(username, user_public_key_path, ca_cert_path, ca_private_key_path)

def generar_codigo_verificacion():
    return str(random.randint(100000, 999999))

def enviar_codigo_verificacion(codigo, correo):
    asunto = "Código de Verificación"
    cuerpo = f"Tu código de verificación es: {codigo}"

    mensaje = MIMEMultipart()
    mensaje['From'] = EMAIL_ADDRESS
    mensaje['To'] = correo
    mensaje['Subject'] = asunto
    mensaje.attach(MIMEText(cuerpo, 'plain'))

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as servidor:
            servidor.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
            servidor.sendmail(EMAIL_ADDRESS, correo, mensaje.as_string())
        print("Correo enviado exitosamente.")
    except smtplib.SMTPException as e:
        print(f"Error al enviar el correo: {e}")

def verificar_codigo(codigo_ingresado, codigo_enviado):
    return codigo_ingresado == codigo_enviado

def registrar_intento(username):
    if username not in attempts:
        attempts[username] = 0
    attempts[username] += 1

def bloquear_usuario(username):
    if attempts.get(username, 0) >= 5:
        print("Cuenta bloqueada temporalmente.")
        return True
    return False

def iniciar_sesion(username, password):
    if bloquear_usuario(username):
        return False

    users = load_users()
    if username not in users:
        print("El usuario no existe.")
        return False

    stored_password = users[username]['password']
    stored_salt = urlsafe_b64decode(users[username]['salt'])
    hash_correo = users[username]['correo_hash']

    if verificar_contrasena(password, stored_password.encode('utf-8'), stored_salt):
        print("Contraseña correcta. Iniciando verificación en dos pasos...")
        correo_proporcionado = input("Introduzca su correo: ")
        hash_proporcionado = sha256(correo_proporcionado.encode()).hexdigest()
        if hash_correo != hash_proporcionado:
            print("El correo que ha introducido no es correcto")
            menu_principal()
        cert_path = f"{username}_certificate.pem"
        ca_cert_path = "ca_cert.pem"
        if not validar_certificado(cert_path, ca_cert_path):
            print("Certificado no válido o caducado.")
            menu_principal()
        codigo_verificacion = generar_codigo_verificacion()
        enviar_codigo_verificacion(codigo_verificacion, correo_proporcionado)
        codigo_ingresado = input("Ingresa el código de verificación enviado a tu correo: ")
        if verificar_codigo(codigo_ingresado, codigo_verificacion):
            print("Inicio de sesión exitoso.")
            return True
        else:
            print("Código de verificación incorrecto.")
            registrar_intento(username)
            return False
    else:
        print("Contraseña incorrecta.")
        registrar_intento(username)
        return False

def generar_claves_rsa():
    key_r = RSA.generate(2048)
    private_key = key_r.export_key()
    public_key = key_r.publickey().export_key()
    return private_key, public_key

def cifrar_datos_chacha20(data):
    cipher = ChaCha20.new(key=key, nonce=nonce)
    ciphertext = cipher.encrypt(data.encode())
    return urlsafe_b64encode(ciphertext).decode('utf-8')

def descifrar_datos_chacha20(ciphertext):
    ct = urlsafe_b64decode(ciphertext)
    cipher = ChaCha20.new(key=key, nonce=nonce)
    plaintext = cipher.decrypt(ct)
    return plaintext.decode('utf-8')

def cifrar_enf_rsa(enfermedad_r,public_key_path):
    with open(public_key_path, "rb") as file:
        public_key_paciente = file.read()
    rsa_enf = RSA.import_key(public_key_paciente)
    cipher_rsa = PKCS1_OAEP.new(rsa_enf)
    enfermedad_bytes = enfermedad_r.encode('utf-8')
    encrypted_key = cipher_rsa.encrypt(enfermedad_bytes)
    return urlsafe_b64encode(encrypted_key).decode('utf-8')

def descifrar_enf_rsa(enfermedad_d, private_key_path):
    with open(private_key_path, "rb") as file:
        private_key = file.read()
    rsa_key = RSA.import_key(private_key)
    cipher_rsa = PKCS1_OAEP.new(rsa_key)
    encrypted_key = urlsafe_b64decode(enfermedad_d)
    enfermedad_key = cipher_rsa.decrypt(encrypted_key)
    return enfermedad_key.decode('utf-8')

def actualizar_contrasena(username, new_password):
    if not validar_contrasena(new_password):
        return

    users = load_users()
    if username not in users:
        print("El usuario no existe.")
        return

    hashed_password, salt = generar_hash_contrasena(new_password)
    users[username]['password'] = hashed_password.decode('utf-8')
    users[username]['salt'] = urlsafe_b64encode(salt).decode('utf-8')
    save_users(users)
    print("Contraseña actualizada con éxito.")

def eliminar_usuario(username):
    users = load_users()
    if username not in users:
        print(f"Usuario '{username}' no encontrado.")
        return
    del users[username]
    save_users(users)
    print(f"Usuario '{username}' eliminado con éxito.")
    menu_principal()

def agregar_enfermedad(paciente, enfermedad, medico):
    users = load_users()
    if paciente in users:
        public_key_paciente_path = f"{paciente}_public_key.pem"
        private_key_medico_path = f"{medico}_private_key_medico.pem"
        if not os.path.exists(public_key_paciente_path) or not os.path.exists(private_key_medico_path):
            print("Error: Claves necesarias no encontradas.")
            return
        medico_cert_path = f"{medico}_certificate.pem"
        ca_cert_path = "ca_cert.pem"
        if not validar_certificado(medico_cert_path, ca_cert_path):
            print("Certificado del médico no válido o caducado.")
            menu_usuario(medico)
        firma_medico = firmar_datos(enfermedad, private_key_medico_path)
        enfermedad_cifrada = cifrar_enf_rsa(enfermedad, public_key_paciente_path)
        if 'enfermedades' not in users[paciente]:
            users[paciente]['enfermedades'] = []
        users[paciente]['enfermedades'].append({
            'enfermedad': enfermedad_cifrada,
            'firma': firma_medico,
            'medico': medico
        })
        save_users(users)
        print(f"La firma ha sido añadida, '{firma_medico}'")
        print(f"Enfermedad '{enfermedad}' (cifrada) añadida para el paciente '{paciente}'.")
    else:
        print(f"Paciente '{paciente}' no encontrado en el archivo JSON.")

def ver_expedientes(paciente):
    users = load_users()
    if paciente in users:
        private_key_paciente_path = f"{paciente}_private_key.pem"
        if not os.path.exists(private_key_paciente_path):
            print("Error: No se pudo obtener la clave privada del paciente.")
            return
        paciente_cert_path = f"{paciente}_certificate.pem"
        ca_cert_path = "ca_cert.pem"
        if not validar_certificado(paciente_cert_path, ca_cert_path):
            print("Certificado del médico no válido o caducado.")
            return False
        if 'enfermedades' in users[paciente]:
            for enfermedad_data in users[paciente]['enfermedades']:
                print(f"Enfermedad cifrada: {enfermedad_data['enfermedad']}")
                enfermedad_descifrada = descifrar_enf_rsa(enfermedad_data['enfermedad'], private_key_paciente_path)
                medico = enfermedad_data['medico']
                public_key_medico_path = f"{medico}_public_key_medico.pem"
                firma_valida = verificar_firma(enfermedad_descifrada, enfermedad_data['firma'], public_key_medico_path)

                print(f"Enfermedad descifrada: {enfermedad_descifrada}")
                print(f"Firma válida: {firma_valida}")
        else:
            print(f"No hay enfermedades registradas para el paciente '{paciente}'.")
    else:
        print(f"Paciente '{paciente}' no encontrado en el archivo JSON.")

def enviar_mensaje(paciente, nombre_medico, mensaje):
    users = load_users()
    if nombre_medico in users:
        mensaje_cifrado = cifrar_datos_chacha20(mensaje)
        hmac_mensaje = generar_hmac(mensaje_cifrado)
        mensaje_enviado = {
            "de": paciente,
            "contenido": mensaje_cifrado,
            "hmac": hmac_mensaje
        }
        if 'mensajes' not in users[nombre_medico]:
            users[nombre_medico]['mensajes'] = []
        users[nombre_medico]['mensajes'].append(mensaje_enviado)
        save_users(users)
        print("Tu mensaje se ha enviado correctamente")
        menu_usuario(paciente)
    else:
        print(f"El médico '{nombre_medico}' no está registrado en el sistema.")
        menu_usuario(paciente)

def ver_mensajes(usuario):
    users = load_users()
    if usuario in users:
        mensajes = users[usuario].get("mensajes", [])
        #mostrar mensajes
        if mensajes:
            print(f"Mensajes recibidos del Dr./Dra. {usuario}:")
            for i, mensaje in enumerate(mensajes, start=1):
                print(f"{i}. De: {mensaje['de']}")
        else:
            print(f"El Dr./Dra. {usuario} no tiene mensajes.")
    else:
        print("No tienes nuevos mensajes")
    menu_mensajes(usuario)

def menu_mensajes(usuario):
    users = load_users()
    print("\n1. Ver mensaje de un paciente")
    print("2. Salir")
    opcion = input("Selecciona una opción: ")
    if opcion == '1':
        paciente = input("Introduzca el nombre del paciente para ver sus mensajes: ")
        mensajes = users[usuario].get("mensajes", [])
        mensajes_paciente = [mensaje for mensaje in mensajes if mensaje["de"].lower() == paciente.lower()]
        if mensajes_paciente:
            print(f"Mensajes del paciente '{paciente}' recibidos por el Dr./Dra. {usuario}:")
            for i, mensaje in enumerate(mensajes_paciente, start=1):
                hmac_calculado = generar_hmac(mensaje["contenido"])
                if hmac_calculado == mensaje["hmac"]:
                    print("(HMAC verificado)")
                else:
                    print("Mensaje corrupto o alterado (HMAC no coincide).")
                    menu_mensajes(usuario)
                mensaje_cifrado = mensaje["contenido"]
                mensaje_descifrado = descifrar_datos_chacha20(mensaje_cifrado)
                print(f"Mensaje cifrado {i}: {mensaje_cifrado}")
                print(f"Mensaje {i}: {mensaje_descifrado}")
        else:
            print(f"No se encontraron mensajes del paciente '{paciente}' para el Dr./Dra. {usuario}.")
        menu_mensajes(usuario)
    elif opcion == '2':
        menu_usuario(usuario)
    else:
        print("Opcion no válida")
        menu_mensajes(usuario)
def menu_usuario(usuario):
    while True:
        users = load_users()
        if users[usuario]['rol'] == 'paciente':
            print("\n1. Mensaje a médico")
            print("2. Ver mi expediente")
            print("3. Opciones avanzadas")
            print("4. Salir")
            opcion = input("Selecciona una opción: ")

            if opcion == '1':
                medico = input("Introduzca el nombre de su médico: ")
                mensaje = input("Introduce el mensaje: ")
                enviar_mensaje(usuario, medico, mensaje)
            elif opcion == '2':
                print("Viendo expediente...")
                ver_expedientes(usuario)
            elif opcion == '3':
                opciones_avanzadas(usuario)
            elif opcion == '4':
                print("Saliendo...")
                break
            else:
                print("Opción no válida.")
        else:
            print("\n1. Añadir enfermedad")
            print("2. Ver mensajes")
            print("3. Opciones avanzadas")
            print("4. Salir")
            opcion = input("Selecciona una opción: ")

            if opcion == '1':
                paciente = input("Ingresa el nombre del paciente: ")
                enfermedad = input("Ingresa la enfermedad: ")
                agregar_enfermedad(paciente, enfermedad, usuario)
            elif opcion == '2':
                ver_mensajes(usuario)
            elif opcion == '3':
                opciones_avanzadas(usuario)
            elif opcion == '4':
                print("Saliendo...")
                break
            else:
                print("Opción no válida.")

def opciones_avanzadas(usuario):
    while True:
        print("\n1. Actualizar contraseña")
        print("2. Eliminar usuario")
        print("3. Salir")
        opcion = input("Selecciona una opción: ")

        if opcion == '1':
            usuario = input("Ingresa el nombre de usuario: ")
            new_password = input("Ingresa la nueva contraseña: ")
            actualizar_contrasena(usuario, new_password)
        elif opcion == '2':
            eliminar_usuario(usuario)
        elif opcion == '3':
            print("Saliendo...")
            break
        else:
            print("Opción no válida.")


def menu_principal():
    while True:
        print("\n1. Registrar usuario")
        print("2. Iniciar sesión")
        print("3. Salir")
        opcion = input("Selecciona una opción: ")

        if opcion == '1':
            dni = input("Ingresa tu DNI: ")
            usuario = input("Ingresa un nombre de usuario: ")
            contrasena = input("Ingresa una contraseña: ")
            rol = input("Ingresa el rol (paciente/medico): ")
            correo = input("Ingresa tu correo electronico: ")
            registrar_usuario(dni, usuario, contrasena, rol, correo)
        elif opcion == '2':
            usuario = input("Ingresa tu nombre de usuario: ")
            contrasena = input("Ingresa tu contraseña: ")
            if iniciar_sesion(usuario, contrasena):
                menu_usuario(usuario)
        elif opcion == '3':
            print("Saliendo...")
            exit(0)
        else:
            print("Opción no válida.")

def comprobar_ca():
    ca_cert_path = "ca_cert.pem"
    ca_private_key_path = "ca_private_key.pem"

    # Comprobar si el certificado de la CA y la clave privada existen
    if os.path.exists(ca_cert_path) and os.path.exists(ca_private_key_path):
        print("CA raíz y clave privada ya existen.")
        return None
    else:
        generar_ca()

if __name__ == "__main__":
    print("\nIniciando aplicación...\n")

    print("\nComprobando certificado raiz...\n")

    comprobar_ca()

    menu_principal()