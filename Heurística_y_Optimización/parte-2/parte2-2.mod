# Definicion de conjuntos
set FRANJAS;        # {1..n}
set AUTOBUSES;      # {1..m}
set TALLERES;       # {1..u}

# Parámetros
param c{AUTOBUSES,AUTOBUSES} >= 0;   
param o{FRANJAS, TALLERES} binary;    

# Definicion de variables de decision
# Variables principales
var x{i in AUTOBUSES, s in FRANJAS, t in TALLERES} binary;       

# Variables auxiliares - solo para pares únicos i < j
var y{i in AUTOBUSES, j in AUTOBUSES, s in FRANJAS: i < j} binary;      

# Funcion Objetivo: minimizar el numero de pasajeros asignados a la misma franja, pero en distintos talleres
# Solo considerar pares únicos
minimize Choques:
    sum{i in AUTOBUSES, j in AUTOBUSES, s in FRANJAS: i < j} 
        (c[i,j] + c[j,i]) * y[i,j,s];

# Constraint 1: Cada autobús asignado exactamente a una franja y un taller (s,t) disponible
s.t. Constraint1{i in AUTOBUSES}:
    sum{s in FRANJAS, t in TALLERES} x[i,s,t] = 1;

# Constraint 2: Cada franja disponible en cada taller (s,t) solo puede tener como máximo un autobús
s.t. Constraint2{s in FRANJAS, t in TALLERES}:
    sum{i in AUTOBUSES} x[i,s,t] <= 1;

# Constraint 3: Prohibir usar franjas no disponibles: x[i,s,t] = 0 si o[s, t] = 0
s.t. Constraint3{i in AUTOBUSES, s in FRANJAS, t in TALLERES}:
    x[i,s,t] <= o[s, t];

# Constraint 4: y[i,j,s] = 1 si ambos autobuses en la misma franja (no hace falta restar coincidencias en mismo taller)
# Solo para i < j
s.t. Constraint4{i in AUTOBUSES, j in AUTOBUSES, s in FRANJAS: i < j}:
    y[i,j,s] >= sum{t in TALLERES} x[i,s,t] + sum{t in TALLERES} x[j,s,t] - 1;

# Constraint 5: y <= sum de asignaciones de i (y[i,j,s] no puede valer 1 si el autobús i no está asignado a la franja)
# Solo para i < j
s.t. Constraint5{i in AUTOBUSES, j in AUTOBUSES, s in FRANJAS: i < j}:
    y[i,j,s] <= sum{t in TALLERES} x[i,s,t];

# Constraint 6: y <= sum de asignaciones de j (y[i,j,s] no puede valer 1 si el autobús j no está asignado a la franja)
# Solo para i < j
s.t. Constraint6{i in AUTOBUSES, j in AUTOBUSES, s in FRANJAS: i < j}:
    y[i,j,s] <= sum{t in TALLERES} x[j,s,t];

end;