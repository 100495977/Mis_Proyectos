#include "logger.h"
#include <stdio.h>
#include <stdlib.h>

void *log_operation_1_svc(LogEntry *entry, struct svc_req *rqstp) {
    static char *dummy = "ok";
    printf("%s %s %s\n", entry->user, entry->operation, entry->datetime);
    fflush(stdout);
    return (void *)&dummy;
}


