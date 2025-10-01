from enum import Enum

import argparse
import socket
import os
import requests


class Client :

    # Atributos estaticos
    connected_user = None
    listening_socket = None
    listener_thread = None


    # ******************** TYPES *********************

    # *

    # * @brief Return codes for the protocol methods

    class RC(Enum) :

        OK = 0

        ERROR = 1

        USER_ERROR = 2

    # ****************** ATTRIBUTES ******************

    _server = "127.0.0.1"

    _port = 12345

    # ******************** METHODS *******************

    # Metodo para obtener le fecha y hora desde el servicio web
    @staticmethod

    def get_current_datetime():
        try:
            r = requests.get("http://127.0.0.1:5000/datetime", timeout=2)
            return r.text
        except:
            return "00/00/0000 00:00:00"

    # Metodo REGISTER
    @staticmethod

    def register(user):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.connect((Client._server, Client._port))
                datetime = Client.get_current_datetime()
                s.sendall(b"REGISTER\0")
                s.sendall(user.encode() + b"\0")
                s.sendall(datetime.encode() + b"\0")
                code = s.recv(1)
                if not code:
                    print("c> REGISTER FAIL")
                    return Client.RC.ERROR
                if code[0] == 0:
                    print("c> REGISTER OK")
                    return Client.RC.OK
                elif code[0] == 1:
                    print("c> USERNAME IN USE")
                    return Client.RC.USER_ERROR
                else:
                    print("c> REGISTER FAIL")
                    return Client.RC.ERROR
        except:
            print("c> REGISTER FAIL")
            return Client.RC.ERROR

    # Metodo UNREGISTER
    @staticmethod

    def unregister(user):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.connect((Client._server, Client._port))
                datetime = Client.get_current_datetime()
                s.sendall(b"UNREGISTER\0")
                s.sendall(user.encode() + b"\0")
                s.sendall(datetime.encode() + b"\0")
                code = s.recv(1)
                if not code:
                    print("c> UNREGISTER FAIL")
                    return Client.RC.ERROR
                if code[0] == 0:
                    print("c> UNREGISTER OK")
                    return Client.RC.OK
                elif code[0] == 1:
                    print("c> USER DOES NOT EXIST")
                    return Client.RC.USER_ERROR
                else:
                    print("c> UNREGISTER FAIL")
                    return Client.RC.ERROR
        except:
            print("c> UNREGISTER FAIL")
            return Client.RC.ERROR

    # Metodo para manejar las solicitudes entrantes de los clientes
    @staticmethod

    def handle_requests():
        import threading

        while True:
            try:
                conn, addr = Client.listening_socket.accept()   # Se acepta una nueva conexion

                with conn:
                    cmd = Client._recv_str(conn)    # Lee el comando recibido

                    if cmd == "GET FILE":
                        file_path = Client._recv_str(conn)  # Lee el archivo solicitado

                        if not os.path.exists(file_path):
                            conn.sendall(b"\x01")  # No existe el archivo
                        else:
                            conn.sendall(b"\x00")  # OK
                            file_size = os.path.getsize(file_path)
                            conn.sendall(str(file_size).encode() + b"\0")

                            with open(file_path, "rb") as f:
                                while True:
                                    chunk = f.read(4096)    # Lee el archivo en trozos
                                    if not chunk:
                                        break
                                    conn.sendall(chunk)     # Envía el contenido del archivo
                    else:   # Si no es el comando esperado, no hace nada
                        pass

            except Exception as e:
                import traceback
                traceback.print_exc()
                break

    # Metodo CONNECT
    @staticmethod

    def connect(user):
        import threading
        import random

        if Client.connected_user == user:
            print("c> USER ALREADY CONNECTED")
            return Client.RC.USER_ERROR

        try:
            # Si hay un usuario ya conectado, desconectar primero
            if Client.connected_user:
                Client.disconnect(Client.connected_user)

            # Crea un puerto de escucha aleatorio
            port = random.randint(20000, 30000)
            Client.listening_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            Client.listening_socket.bind(('', port))
            Client.listening_socket.listen()

            # Lanza un hilo que atiende solicitudes entrantes
            Client.listener_thread = threading.Thread(target=Client.handle_requests, daemon=True)
            Client.listener_thread.start()

            # Registrar conexión con el servidor
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.connect((Client._server, Client._port))
                datetime = Client.get_current_datetime()
                s.sendall(b"CONNECT\0")
                s.sendall(user.encode() + b"\0")
                s.sendall(datetime.encode() + b"\0")
                s.sendall(str(port).encode() + b"\0")
                code = s.recv(1)

                if not code:
                    print("c> CONNECT FAIL")
                    return Client.RC.ERROR

                if code[0] == 0:
                    Client.connected_user = user
                    print("c> CONNECT OK")
                    return Client.RC.OK
                elif code[0] == 1:
                    print("c> CONNECT FAIL, USER DOES NOT EXIST")
                    return Client.RC.USER_ERROR
                elif code[0] == 2:
                    print("c> USER ALREADY CONNECTED")
                    return Client.RC.USER_ERROR
                else:
                    print("c> CONNECT FAIL")
                    return Client.RC.ERROR

        except Exception as e:
            print("c> CONNECT FAIL:", str(e))
            return Client.RC.ERROR

    # Metodo DISCONNECT
    @staticmethod
    
    def disconnect(user):
        try:
            # Se cierra el socket de escucha y detiene el hilo en caso de que exista
            if Client.listening_socket:
                Client.listening_socket.close()
                Client.listening_socket = None
            
            if Client.listener_thread:
                Client.listener_thread = None  # El hilo se detendrá automáticamente al cerrar el socket

            # Notifica al servidor
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(3)
                s.connect((Client._server, Client._port))
                datetime = Client.get_current_datetime()
                s.sendall(b"DISCONNECT\0")
                s.sendall(user.encode() + b"\0")
                s.sendall(datetime.encode() + b"\0")
                
                code = s.recv(1)
                if not code:
                    print("c> DISCONNECT FAIL")
                    return Client.RC.ERROR

                if code[0] == 0:
                    Client.connected_user = None
                    print("c> DISCONNECT OK")
                    return Client.RC.OK
                elif code[0] == 1:
                    print("c> DISCONNECT FAIL, USER DOES NOT EXIST")
                    return Client.RC.USER_ERROR
                elif code[0] == 2:
                    print("c> DISCONNECT FAIL, USER NOT CONNECTED")
                    return Client.RC.USER_ERROR
                else:
                    print("c> DISCONNECT FAIL")
                    return Client.RC.ERROR

        except socket.timeout:
            print("c> DISCONNECT FAIL")
            return Client.RC.ERROR
        except ConnectionError:
            print("c> DISCONNECT FAIL")
            return Client.RC.ERROR
        except Exception as e:
            print("c> DISCONNECT FAIL")
            return Client.RC.ERROR
        finally:
            # Cerrar correctamente socket y limpiar estado
            Client.connected_user = None
            if Client.listening_socket:
                try:
                    Client.listening_socket.shutdown(socket.SHUT_RDWR)
                except:
                    pass
                Client.listening_socket.close()
                Client.listening_socket = None
            Client.listener_thread = None

    # Metodo PUBLISH
    @staticmethod

    def publish(fileName, description):
        if Client.connected_user is None:
            print("c> PUBLISH FAIL , USER NOT CONNECTED")
            return Client.RC.USER_ERROR
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.connect((Client._server, Client._port))
                datetime = Client.get_current_datetime()
                s.sendall(b"PUBLISH\0")
                s.sendall(Client.connected_user.encode() + b"\0")
                s.sendall(datetime.encode() + b"\0")
                s.sendall(fileName.encode() + b"\0")
                s.sendall(description.encode() + b"\0")
                code = s.recv(1)
                if not code:
                    print("c> PUBLISH FAIL")
                    return Client.RC.ERROR
                if code[0] == 0:
                    print("c> PUBLISH OK")
                    return Client.RC.OK
                elif code[0] == 1:
                    print("c> PUBLISH FAIL , USER DOES NOT EXIST")
                elif code[0] == 2:
                    print("c> PUBLISH FAIL , USER NOT CONNECTED")
                elif code[0] == 3:
                    print("c> PUBLISH FAIL , CONTENT ALREADY PUBLISHED")
                else:
                    print("c> PUBLISH FAIL")
                return Client.RC.USER_ERROR
        except:
            print("c> PUBLISH FAIL")
            return Client.RC.ERROR

    # Metodo DELETE
    @staticmethod

    def delete(fileName):
        if Client.connected_user is None:
            print("c> DELETE FAIL , USER NOT CONNECTED")
            return Client.RC.USER_ERROR
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.connect((Client._server, Client._port))
                datetime = Client.get_current_datetime()
                s.sendall(b"DELETE\0")
                s.sendall(Client.connected_user.encode() + b"\0")
                s.sendall(datetime.encode() + b"\0")
                s.sendall(fileName.encode() + b"\0")
                code = s.recv(1)
                if not code:
                    print("c> DELETE FAIL")
                    return Client.RC.ERROR
                if code[0] == 0:
                    print("c> DELETE OK")
                    return Client.RC.OK
                elif code[0] == 1:
                    print("c> DELETE FAIL , USER DOES NOT EXIST")
                elif code[0] == 2:
                    print("c> DELETE FAIL , USER NOT CONNECTED")
                elif code[0] == 3:
                    print("c> DELETE FAIL , CONTENT NOT PUBLISHED")
                else:
                    print("c> DELETE FAIL")
                return Client.RC.USER_ERROR
        except:
            print("c> DELETE FAIL")
            return Client.RC.ERROR

    # Metodo LIST_USERS
    @staticmethod

    def listusers():
        try:
            # Verifica conexión del usuario actual
            if Client.connected_user is None:
                print("c> LIST_USERS FAIL, USER NOT CONNECTED")
                return Client.RC.USER_ERROR

            # Se conecta al servidor
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(5)
                s.connect((Client._server, Client._port))
                datetime = Client.get_current_datetime()
                s.sendall(b"LIST_USERS\0")
                s.sendall(Client.connected_user.encode() + b"\0")
                s.sendall(datetime.encode() + b"\0")
                
                code = s.recv(1)
                if not code:
                    print("c> LIST_USERS FAIL (no response from server)")
                    return Client.RC.ERROR

                if code[0] == 0:
                    print("c> LIST_USERS OK")
                    
                    # Recibe el número de usuarios
                    num_users_str = Client._recv_str(s)
                    try:
                        num_users = int(num_users_str)
                    except ValueError:
                        print("c> LIST_USERS FAIL (invalid user count)")
                        return Client.RC.ERROR
                    
                    # Recibe la lista de usuarios
                    for _ in range(num_users):
                        username = Client._recv_str(s)
                        ip = Client._recv_str(s)
                        port = Client._recv_str(s)
                        print(f"      {username} {ip} {port}")
                    
                    return Client.RC.OK
                    
                elif code[0] == 1:
                    print("c> LIST_USERS FAIL, USER DOES NOT EXIST")
                    return Client.RC.USER_ERROR
                elif code[0] == 2:
                    print("c> LIST_USERS FAIL, USER NOT CONNECTED")
                    return Client.RC.USER_ERROR
                else:
                    print("c> LIST_USERS FAIL")
                    return Client.RC.ERROR

        except socket.timeout:
            print("c> LIST_USERS FAIL (timeout)")
            return Client.RC.ERROR
        except ConnectionRefusedError:
            print("c> LIST_USERS FAIL (connection refused)")
            return Client.RC.ERROR
        except Exception as e:
            print(f"c> LIST_USERS FAIL: {str(e)}")
            return Client.RC.ERROR

    # Metodo LIST_CONTENT
    @staticmethod

    def listcontent(user):
        if Client.connected_user is None:
            print("c> LIST_CONTENT FAIL , USER NOT CONNECTED")
            return Client.RC.USER_ERROR
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.connect((Client._server, Client._port))
                datetime = Client.get_current_datetime()
                s.sendall(b"LIST_CONTENT\0")
                s.sendall(Client.connected_user.encode() + b"\0")
                s.sendall(datetime.encode() + b"\0")
                s.sendall(user.encode() + b"\0")
                code = s.recv(1)
                if not code:
                    print("c> LIST_CONTENT FAIL")
                    return Client.RC.ERROR
                if code[0] == 0:
                    print("c> LIST_CONTENT OK")
                    num = int(Client._recv_str(s))
                    for _ in range(num):
                        file = Client._recv_str(s)
                        print(f"      {file}")
                    return Client.RC.OK
                elif code[0] == 1:
                    print("c> LIST_CONTENT FAIL , USER DOES NOT EXIST")
                elif code[0] == 2:
                    print("c> LIST_CONTENT FAIL , USER NOT CONNECTED")
                elif code[0] == 3:
                    print("c> LIST_CONTENT FAIL , REMOTE USER DOES NOT EXIST")
                else:
                    print("c> LIST_CONTENT FAIL")
                return Client.RC.USER_ERROR
        except Exception as e:
            print("c> LIST_CONTENT FAIL:", str(e))
            return Client.RC.ERROR

    # Metodo que lee una cadena terminada en \0
    @staticmethod
    
    def _recv_str(sock):
        buf = bytearray()
        while True:
            byte = sock.recv(1)
            if not byte:
                break
            if byte == b'\0':
                break
            buf.extend(byte)
        result = buf.decode()
        return result

    # Metodo GET_FILE
    @staticmethod
    
    def getfile(user_name, remote_file_name, local_file_name):
        if Client.connected_user is None:
            print("c> GET_FILE FAIL , USER NOT CONNECTED")
            return Client.RC.USER_ERROR

        try:
            # Se obtiene la IP y el puerto del usuario remoto usando LIST_USERS
            user_ip = None
            user_port = None

            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.connect((Client._server, Client._port))
                datetime = Client.get_current_datetime()
                s.sendall(b"GET_FILE\0")
                s.sendall(Client.connected_user.encode() + b"\0")
                s.sendall(datetime.encode() + b"\0")
                code = s.recv(1)
                if not code or code[0] != 0:
                    print("c> GET_FILE FAIL")
                    return Client.RC.ERROR

                num_users = int(Client._recv_str(s))
                for _ in range(num_users):
                    u_name = Client._recv_str(s)
                    ip = Client._recv_str(s)
                    port = Client._recv_str(s)
                    if u_name == user_name:
                        user_ip = ip
                        user_port = int(port)
                        break

            if user_ip is None or user_port is None:
                print("c> GET_FILE FAIL , REMOTE USER NOT FOUND")
                return Client.RC.USER_ERROR

            # Conectarse al cliente remoto
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client_socket:
                client_socket.connect((user_ip, user_port))

                # Solicitar el archivo
                client_socket.sendall(b"GET FILE\0")
                client_socket.sendall(remote_file_name.encode() + b"\0")

                # Recibir código de respuesta
                code = client_socket.recv(1)
                if not code:
                    print("c> GET_FILE FAIL")
                    return Client.RC.ERROR

                if code[0] == 1:
                    print("c> GET_FILE FAIL , FILE NOT EXIST")
                    return Client.RC.USER_ERROR
                elif code[0] != 0:
                    print("c> GET_FILE FAIL")
                    return Client.RC.ERROR

                # Recibir el tamaño del archivo
                file_size = int(Client._recv_str(client_socket))

                # Recibir el contenido del archivo
                with open(local_file_name, "wb") as f:
                    received = 0
                    while received < file_size:
                        chunk = client_socket.recv(min(4096, file_size - received))
                        if not chunk:
                            raise IOError("Transfer interrupted")
                        f.write(chunk)
                        received += len(chunk)

            print("c> GET_FILE OK")
            return Client.RC.OK

        except Exception as e:
            print("c> GET_FILE FAIL")
            if os.path.exists(local_file_name):
                os.remove(local_file_name)
            return Client.RC.ERROR

    # *

    # **

    # * @brief Command interpreter for the client. It calls the protocol functions.

    @staticmethod

    def shell():

        while (True) :

            try :

                command = input("c> ")

                line = command.split(" ")

                if (len(line) > 0):

                    line[0] = line[0].upper()

                    if (line[0]=="REGISTER") :

                        if (len(line) == 2) :

                            Client.register(line[1])

                        else :

                            print("Syntax error. Usage: REGISTER <userName>")

                    elif(line[0]=="UNREGISTER") :

                        if (len(line) == 2) :

                            Client.unregister(line[1])

                        else :

                            print("Syntax error. Usage: UNREGISTER <userName>")

                    elif(line[0]=="CONNECT") :

                        if (len(line) == 2) :

                            Client.connect(line[1])

                        else :

                            print("Syntax error. Usage: CONNECT <userName>")

                    elif(line[0]=="PUBLISH") :

                        if (len(line) >= 3) :

                            #  Remove first two words

                            description = ' '.join(line[2:])

                            Client.publish(line[1], description)

                        else :

                            print("Syntax error. Usage: PUBLISH <fileName> <description>")

                    elif(line[0]=="DELETE") :

                        if (len(line) == 2) :

                            Client.delete(line[1])

                        else :

                            print("Syntax error. Usage: DELETE <fileName>")

                    elif(line[0]=="LIST_USERS") :

                        if (len(line) == 1) :

                            Client.listusers()

                        else :

                            print("Syntax error. Use: LIST_USERS")

                    elif(line[0]=="LIST_CONTENT") :

                        if (len(line) == 2) :

                            Client.listcontent(line[1])

                        else :

                            print("Syntax error. Usage: LIST_CONTENT <userName>")

                    elif(line[0]=="DISCONNECT") :

                        if (len(line) == 2) :

                            Client.disconnect(line[1])

                        else :

                            print("Syntax error. Usage: DISCONNECT <userName>")

                    elif(line[0]=="GET_FILE") :

                        if (len(line) == 4) :

                            Client.getfile(line[1], line[2], line[3])

                        else :

                            print("Syntax error. Usage: GET_FILE <userName> <remote_fileName> <local_fileName>")

                    elif(line[0]=="QUIT") :

                        if (len(line) == 1) :

                            break

                        else :

                            print("Syntax error. Use: QUIT")

                    else :

                        print("Error: command " + line[0] + " not valid.")

            except Exception as e:

                print("Exception: " + str(e))

    # *

    # * @brief Prints program usage

    @staticmethod

    def usage() :

        print("Usage: python3 client.py -s <server> -p <port>")

    # *

    # * @brief Parses program execution arguments

    @staticmethod

    def  parseArguments(argv) :

        parser = argparse.ArgumentParser()

        parser.add_argument('-s', type=str, required=True, help='Server IP')

        parser.add_argument('-p', type=int, required=True, help='Server Port')

        args = parser.parse_args()

        if (args.s is None):

            parser.error("Usage: python3 client.py -s <server> -p <port>")

            return False

        if ((args.p < 1024) or (args.p > 65535)):

            parser.error("Error: Port must be in the range 1024 <= port <= 65535");

            return False;

        Client._server = args.s

        Client._port = args.p

        return True

    # ******************** MAIN *********************

    @staticmethod

    def main(argv) :

        if (not Client.parseArguments(argv)) :

            Client.usage()

            return

        #  Write code here

        Client.shell()

        print("+++ FINISHED +++")

if __name__=="__main__":

    Client.main([])