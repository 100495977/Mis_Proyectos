# Definicion de conjuntos y parametros
set AUTOBUSES;
set FRANJAS;

# Parametros escalares
param d{AUTOBUSES};   # Distancia a la que se encuentra cada autobús del taller t
param p{AUTOBUSES};   # Número de pasajeros que han contratado el servicio de cada autobús
param kd;        # Coste por km que se debe asumir
param kp;        # Penalización por pasajero 



# Definicion de variables de decision
var x{AUTOBUSES, FRANJAS}, binary;
var y{AUTOBUSES}, binary;


# Funcion Objetivo
minimize CosteTotal:  
    sum{i in AUTOBUSES, j in FRANJAS} kd * d[i] * x[i,j] 
  + sum{i in AUTOBUSES} kp * p[i] * y[i];


# Constraint 1: para cada autobús i, debe estar exactamente en una opción: asignado a una franja o marcado como y[i]
s.t. Constraint1{i in AUTOBUSES}:
    sum{j in FRANJAS} x[i,j] + y[i] = 1;


# Constraint 2: para cada franja j, como máximo un autobús puede asignarse
s.t. Constraint2{j in FRANJAS}:
    sum{i in AUTOBUSES} x[i,j] <= 1;


end;
