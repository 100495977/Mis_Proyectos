        SERVIDOR	         |                  CLIENTE			            |       WEB         |		SERVIDOR RPC
export LOG_RPC_IP=127.0.0.1  |                                              |                   |
./server -p 12345		     |   python3 client.py -s 127.0.0.1 -p 12345	|	python3 web.py  |	   ./logger_server

1. Ejecutamos el comando "make clean" para borrar todos los archivos generados anteriormente con el Makefile
2. Ejecutamos el comando "make" para compilar y generar los ejecutables server y logger_server
3. En la terminal 1 ejecutamos el server mediante:
export LOG_RPC_IP=127.0.0.1
./server -p 12345
4. En la terminal 2 ejecutamos el server RPC mediante:
./logger_server
5. En la terminal 3 ejecutamos el servicio web mediante:
python 3 web.py
6. En otras terminales ejecutamos los clientes. Para ejecutar un cliente usamos:
python3 client.py -s 127.0.0.1 -p 12345
