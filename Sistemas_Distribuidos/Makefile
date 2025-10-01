CC = gcc
CFLAGS = -Wall -g -I/usr/include/tirpc
LDFLAGS = -ltirpc

# Archivos generados por rpcgen
RPCGEN_C = logger_clnt.c logger_svc.c logger_xdr.c
RPCGEN_H = logger.h

all: server logger_server

# Compilacion del server
server: server.c $(RPCGEN_C) $(RPCGEN_H)
	$(CC) $(CFLAGS) -o server server.c logger_clnt.c logger_xdr.c $(LDFLAGS)

# Compilacion del server RPC
logger_server: logger_server.c $(RPCGEN_C) $(RPCGEN_H)
	$(CC) $(CFLAGS) -o logger_server logger_server.c logger_svc.c logger_xdr.c $(LDFLAGS)

# Limpiar archivos generados
clean:
	rm -f *.o server logger_server
