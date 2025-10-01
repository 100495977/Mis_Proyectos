struct LogEntry {
    string user<256>;
    string operation<256>;
    string datetime<256>;
};

program LOGGER_PROG {
    version LOGGER_VERS {
        void LOG_OPERATION(LogEntry) = 1;
    } = 1;
} = 2000;
