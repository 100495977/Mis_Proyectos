#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <errno.h>
#include <pthread.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <sys/socket.h>
#include <signal.h>
#include <rpc/rpc.h>
#include "logger.h"


#define MAX_USERS 100       // Numero maximo de usuarios permitidos
#define MAX_CONTENT 256     // Numero maximo de archivos por usuario
#define BUFFER_SIZE 1024    // Tamaño del buffer para las operaciones

// Estructura para almacenar información de un archivo
typedef struct {
    char file_path[256];
    char description[256];
} FileEntry;

// Estructura para almacenar información de un usuario
typedef struct {
    char username[256];
    int connected;
    char ip[INET_ADDRSTRLEN];
    int port;
    int file_count;
    FileEntry files[100];
} User;

User users[MAX_USERS];  // Almacenar usuarios
int user_count = 0;     // Contador de usuarios registrados
pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;

// Funcion para enviar strings a traves del socket
void send_str(int sock, const char* str) {
    if (send(sock, str, strlen(str) + 1, 0) < 0) {
        perror("send_str failed");
    }
}

// Funcion para recibir cadenas a traves del socket
void recv_str(int sock, char* buf) {
    int i = 0;
    while (1) {
        int r = recv(sock, &buf[i], 1, 0);
        if (r <= 0) {
            perror("recv_str failed");
            buf[0] = '\0';
            break;
        }
        if (buf[i] == '\0') break;
        i++;
    }
}

// Funcion para encontrar un usuario en el sistema
User* find_user(const char* name) {
    for (int i = 0; i < user_count; ++i)
        if (strcmp(users[i].username, name) == 0)
            return &users[i];
    return NULL;
}

// Funcion para encontrar un archivo de un usuario
int find_file(User* u, const char* path) {
    for (int i = 0; i < u->file_count; ++i)
        if (strcmp(u->files[i].file_path, path) == 0)
            return i;
    return -1;
}

// Funcion para el manejo de la conexion con los clientes
void* handle_client(void* arg) {
    int client_sock = *(int*)arg;
    free(arg);

    char operation[BUFFER_SIZE];
    char user[256];
    char datetime[64];

    memset(operation, 0, BUFFER_SIZE);
    recv_str(client_sock, operation);   // Recibe la operacion

    // Segun la operacion solicitada
    if (strcmp(operation, "REGISTER") == 0) {   // REGISTER
        recv_str(client_sock, user);
        recv_str(client_sock, datetime);
        printf("s> OPERATION REGISTER FROM %s AT %s\n", user, datetime);
        pthread_mutex_lock(&lock);
        if (find_user(user)) {
            send(client_sock, "\x01", 1, 0);
        } else {
            strcpy(users[user_count].username, user);
            users[user_count].connected = 0;
            users[user_count].file_count = 0;
            user_count++;
            send(client_sock, "\x00", 1, 0);
        }
        pthread_mutex_unlock(&lock);

    } else if (strcmp(operation, "UNREGISTER") == 0) {  // UNREGISTER
        recv_str(client_sock, user);
        recv_str(client_sock, datetime);
        printf("s> OPERATION UNREGISTER FROM %s AT %s\n", user, datetime);
        pthread_mutex_lock(&lock);
        User* u = find_user(user);
        if (!u) {
            send(client_sock, "\x01", 1, 0);
        } else {
            int idx = u - users;
            users[idx] = users[user_count - 1];
            user_count--;
            send(client_sock, "\x00", 1, 0);
        }
        pthread_mutex_unlock(&lock);

    } else if (strcmp(operation, "CONNECT") == 0) { // CONNECT
        char port_str[16];
        recv_str(client_sock, user);
        recv_str(client_sock, datetime);
        recv_str(client_sock, port_str);
        printf("s> OPERATION CONNECT FROM %s AT %s\n", user, datetime);
        pthread_mutex_lock(&lock);
        User* u = find_user(user);
        if (!u) {
            send(client_sock, "\x01", 1, 0);
        } else if (u->connected) {
            send(client_sock, "\x02", 1, 0);
        } else {
            u->connected = 1;
            u->port = atoi(port_str);
            strcpy(u->ip, "127.0.0.1");
            send(client_sock, "\x00", 1, 0);
        }
        pthread_mutex_unlock(&lock);

    } else if (strcmp(operation, "DISCONNECT") == 0) {  // DISCONNECT
        recv_str(client_sock, user);
        recv_str(client_sock, datetime);
        printf("s> OPERATION DISCONNECT FROM %s AT %s\n", user, datetime);
        pthread_mutex_lock(&lock);
        User* u = find_user(user);
        if (!u) {
            send(client_sock, "\x01", 1, 0);
        } else if (!u->connected) {
            send(client_sock, "\x02", 1, 0);
        } else {
            u->connected = 0;
            send(client_sock, "\x00", 1, 0);
        }
        pthread_mutex_unlock(&lock);

    } else if (strcmp(operation, "PUBLISH") == 0) { // PUBLISH
        char path[256], desc[256];
        recv_str(client_sock, user);
        recv_str(client_sock, datetime);
        recv_str(client_sock, path);
        recv_str(client_sock, desc);
        printf("s> OPERATION PUBLISH FROM %s AT %s\n", user, datetime);
        pthread_mutex_lock(&lock);
        User* u = find_user(user);
        if (!u) send(client_sock, "\x01", 1, 0);
        else if (!u->connected) send(client_sock, "\x02", 1, 0);
        else if (find_file(u, path) != -1) send(client_sock, "\x03", 1, 0);
        else {
            strcpy(u->files[u->file_count].file_path, path);
            strcpy(u->files[u->file_count].description, desc);
            u->file_count++;
            send(client_sock, "\x00", 1, 0);
        }
        pthread_mutex_unlock(&lock);

    } else if (strcmp(operation, "DELETE") == 0) {  // DELETE
        char path[256];
        recv_str(client_sock, user);
        recv_str(client_sock, datetime);
        recv_str(client_sock, path);
        printf("s> OPERATION DELETE FROM %s AT %s\n", user, datetime);
        pthread_mutex_lock(&lock);
        User* u = find_user(user);
        if (!u) send(client_sock, "\x01", 1, 0);
        else if (!u->connected) send(client_sock, "\x02", 1, 0);
        else {
            int idx = find_file(u, path);
            if (idx == -1) send(client_sock, "\x03", 1, 0);
            else {
                u->files[idx] = u->files[u->file_count - 1];
                u->file_count--;
                send(client_sock, "\x00", 1, 0);
            }
        }
        pthread_mutex_unlock(&lock);

    } else if (strcmp(operation, "LIST_USERS") == 0) {  // LIST_USERS
        recv_str(client_sock, user);
        recv_str(client_sock, datetime);
        printf("s> OPERATION LIST_USERS FROM %s AT %s\n", user, datetime);
        pthread_mutex_lock(&lock);
        User* u = find_user(user);
        if (!u) {
            send(client_sock, "\x01", 1, 0);
        } else if (!u->connected) {
            send(client_sock, "\x02", 1, 0);
        } else {
            send(client_sock, "\x00", 1, 0);
            int count = 0;
            for (int i = 0; i < user_count; i++)
                if (users[i].connected) count++;
            char num[16];
            sprintf(num, "%d", count);
            send_str(client_sock, num);
            for (int i = 0; i < user_count; i++) {
                if (users[i].connected) {
                    send_str(client_sock, users[i].username);
                    send_str(client_sock, users[i].ip);
                    char port_str[16];
                    sprintf(port_str, "%d", users[i].port);
                    send_str(client_sock, port_str);
                }
            }
        }
        pthread_mutex_unlock(&lock);

    } else if (strcmp(operation, "LIST_CONTENT") == 0) {    // LIST_CONTENT
        char target[256];
        recv_str(client_sock, user);
        recv_str(client_sock, datetime);
        recv_str(client_sock, target);
        printf("s> OPERATION LIST CONTENT FROM %s AT %s\n", user, datetime);
        pthread_mutex_lock(&lock);
        User* u = find_user(user);
        User* t = find_user(target);
        if (!u) send(client_sock, "\x01", 1, 0);
        else if (!u->connected) send(client_sock, "\x02", 1, 0);
        else if (!t) send(client_sock, "\x03", 1, 0);
        else {
            send(client_sock, "\x00", 1, 0);
            char num[16];
            sprintf(num, "%d", t->file_count);
            send_str(client_sock, num);
            for (int i = 0; i < t->file_count; ++i)
                send_str(client_sock, t->files[i].file_path);
        }
        pthread_mutex_unlock(&lock);

    } else if (strcmp(operation, "GET_FILE") == 0) {    // GET_FILE
        recv_str(client_sock, user);
        recv_str(client_sock, datetime);
        printf("s> OPERATION GET_FILE FROM %s AT %s\n", user, datetime);
        pthread_mutex_lock(&lock);
        User* u = find_user(user);
        if (!u) {
            send(client_sock, "\x01", 1, 0);
        } else if (!u->connected) {
            send(client_sock, "\x02", 1, 0);
        } else {
            send(client_sock, "\x00", 1, 0);
            int count = 0;
            for (int i = 0; i < user_count; i++)
                if (users[i].connected) count++;
            char num[16];
            sprintf(num, "%d", count);
            send_str(client_sock, num);
            for (int i = 0; i < user_count; i++) {
                if (users[i].connected) {
                    send_str(client_sock, users[i].username);
                    send_str(client_sock, users[i].ip);
                    char port_str[16];
                    sprintf(port_str, "%d", users[i].port);
                    send_str(client_sock, port_str);
                }
            }
        }
        pthread_mutex_unlock(&lock);
    }

    // Variable de entorno
    const char *rpc_server_ip = getenv("LOG_RPC_IP");
    if (rpc_server_ip == NULL) {
        fprintf(stderr, "Error: LOG_RPC_IP no está definido en la variable de entorno.\n");
        exit(1);
    }

    // Creamos la variable estructura LogEntry para enviar al servidor RPC
    CLIENT *clnt;
    LogEntry entry;
    entry.user = strdup(user);
    entry.operation = strdup(operation);
    entry.datetime = strdup(datetime);

    // Se conecta con el servidor RPC y registra la operación
    clnt = clnt_create(rpc_server_ip, LOGGER_PROG, LOGGER_VERS, "udp");
    if (clnt == NULL) {
        clnt_pcreateerror(rpc_server_ip);
        exit(1);
    }

    // Se llama al servicio RPC para registrar la operación
    log_operation_1(&entry, clnt);
    clnt_destroy(clnt);

    close(client_sock);
    return NULL;
}

int main(int argc, char* argv[]) {
    if (argc != 3 || strcmp(argv[1], "-p") != 0) {
        fprintf(stderr, "Uso: %s -p <port>\n", argv[0]);
        exit(1);
    }

    int port = atoi(argv[2]);
    if (port < 1024 || port > 65535) {
        fprintf(stderr, "Error: el puerto debe estar entre 1024 y 65535\n");
        exit(1);
    }

    int server_sock = socket(AF_INET, SOCK_STREAM, 0);
    if (server_sock < 0) {
        perror("Error al crear socket");
        exit(1);
    }

    struct sockaddr_in server_addr;
    server_addr.sin_family = AF_INET;
    server_addr.sin_port = htons(port);
    server_addr.sin_addr.s_addr = INADDR_ANY;

    if (bind(server_sock, (struct sockaddr*)&server_addr, sizeof(server_addr)) < 0) {
        perror("Error en bind");
        close(server_sock);
        exit(1);
    }

    if (listen(server_sock, 10) < 0) {
        perror("Error en listen");
        close(server_sock);
        exit(1);
    }

    char ip_str[INET_ADDRSTRLEN];
    inet_ntop(AF_INET, &(server_addr.sin_addr), ip_str, INET_ADDRSTRLEN);
    printf("s> init server %s:%d\ns>\n", ip_str, port);

    signal(SIGINT, exit);   // Señal de interrupcion SIGINT

    while (1) {
        struct sockaddr_in client_addr;
        socklen_t client_len = sizeof(client_addr);
        int* client_sock = malloc(sizeof(int));
        if (!client_sock) {
            perror("malloc failed");
            continue;
        }
        *client_sock = accept(server_sock, (struct sockaddr*)&client_addr, &client_len);
        if (*client_sock < 0) {
            perror("accept failed");
            free(client_sock);
            continue;
        }
        pthread_t tid;
        if (pthread_create(&tid, NULL, handle_client, client_sock) != 0) {
            perror("pthread_create failed");
            close(*client_sock);
            free(client_sock);
            continue;
        }
        pthread_detach(tid);
    }

    close(server_sock); // Se cierra el socket
    return 0;
}
