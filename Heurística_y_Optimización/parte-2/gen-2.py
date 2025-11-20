#!/usr/bin/env python3
import sys
import subprocess
import re

# Funciones para leer y escribir archivos de datos para parte2-2.mod
def leer_archivo(ruta):
    with open(ruta, 'r') as archivo:
        lines = []
        for l in archivo:
            s = l.strip()
            if s == '' or s.startswith('#'):
                continue
            lines.append(s)
    
    # 1) "n m u"
    # 2) "c11 c12 ... c1m"
    # 3) "c21 c22 ... c2m"
    # ...
    # m+1) "cm1 cm2 ... cmm"
    # m+2) "o11 o12 ... o1u"
    # m+3) "o21 o22 ... o2u"
    # ...
    # m+n+1) "on1 on2 ... onu"

    # Línea 1: n m u
    parts = lines[0].split()
    n = int(parts[0])
    m = int(parts[1])
    u = int(parts[2])

    if len(lines) < 1 + m + n:
        raise ValueError(f"El archivo {ruta} no tiene el formato esperado (se necesitan {1 + m + n} líneas con datos: 'n m u', matriz c de {m}x{m}, matriz o de {n}x{u}).")
    
    # Líneas 2 a m+1: matriz c (m x m)
    c = []
    for i in range(1, m+1):
        row = list(map(int, lines[i].split()))
        if len(row) != m:
            raise ValueError(f"La línea {i+1} debe contener exactamente {m} enteros para la matriz c.")
        c.append(row)

    # Líneas m+2 a m+n+1: matriz o (n x u)
    o = []
    for i in range(m+1, m+n+1):
        row = list(map(int, lines[i].split()))
        if len(row) != u:
            raise ValueError(f"La línea {i+1} debe contener exactamente {u} enteros para la matriz o.")
        o.append(row)

    return n, m, u, c, o

def escribir_archivo(ruta, n, m, u, c, o):
    if len(c) != m or any(len(row) != m for row in c):
        raise ValueError(f"La matriz c debe ser de tamaño {m}x{m}.")
    if len(o) != n or any(len(row) != u for row in o):
        raise ValueError(f"La matriz o debe ser de tamaño {n}x{u}.")

    with open(ruta, 'w') as f:
        f.write("data;\n\n")

        # Conjuntos
        franjas = ' '.join(str(i) for i in range(1, n+1))
        autobuses = ' '.join(str(i) for i in range(1, m+1))
        talleres = ' '.join(str(i) for i in range(1, u+1))
        f.write(f"set FRANJAS := {franjas};\n")
        f.write(f"set AUTOBUSES := {autobuses};\n")
        f.write(f"set TALLERES := {talleres};\n\n")

        # Parámetros indexados
        # matriz c: incluir encabezado de columnas numérico 1..m
        f.write("param c: " + ' '.join(str(j+1) for j in range(m)) + " :=\n")
        for i in range(m):
            f.write(f"  {i+1} " + ' '.join(str(c[i][j]) for j in range(m)) + "\n")
        f.write(";\n\n")

        # matriz o: FRANJAS en filas (1..n) y TALLERES en columnas (1..u)
        f.write("param o: " + ' '.join(str(j+1) for j in range(u)) + " :=\n")
        for s in range(n):
            f.write(f"  {s+1} " + ' '.join(str(o[s][t]) for t in range(u)) + "\n")
        f.write(";\n\n")

        f.write("end;\n")

def analizar_resultados(dat_path):
    try:
        # Ejecutar GLPK con el modelo parte2-2.mod usando el .dat generado
        resultado = subprocess.run(
            ['glpsol', '-m', 'parte2-2.mod', '-d', dat_path, '-o', '/dev/stdout'],
            capture_output=True, text=True, check=True
        )

        # El contenido completo (log + listado de columnas) viene por stdout
        contenido = resultado.stdout

        # Extraer valor objetivo
        valor_obj = re.search(r"Objective:\s+\w+\s+=\s+([0-9\-\.eE\+]+)", contenido)
        valor_objetivo = valor_obj.group(1) if valor_obj else "No encontrado"

        # Extraer número de variables y restricciones del log
        log = resultado.stdout
        var_match = re.search(r"Columns:\s+(\d+)", log)
        rest_match = re.search(r"Rows:\s+(\d+)", log)
        num_vars = int(var_match.group(1)) if var_match else 0
        num_rest = int(rest_match.group(1)) if rest_match else 0

        print(f"Valor óptimo de la función objetivo: {valor_objetivo}")
        print(f"Número total de variables de decisión: {num_vars}")
        print(f"Número total de restricciones: {num_rest}")
        print("\nAsignaciones óptimas (x[i,s,t] = 1):")

        # Parsear la tabla de columnas y extraer x activas
        asignaciones = []  # tuplas (i, s, t)
        lineas = contenido.splitlines()
        comienzo_datos = None
        for indice, L in enumerate(lineas):
            if 'No.' in L and 'Column name' in L:
                comienzo_datos = indice + 1
                break
        if comienzo_datos is not None:
            for L in lineas[comienzo_datos:]:
                sline = L.strip()
                if sline == '':
                    break
                if sline.startswith('Integer feasibility') or sline.startswith('KKT.'):
                    break
                if set(sline) <= set('- '):
                    continue
                partes = sline.split()
                if len(partes) < 4:
                    continue
                nombre = partes[1]
                actividad = partes[3]
                try:
                    val = float(actividad)
                except:
                    continue
                mx = re.match(r"x\[(\d+),(\d+),(\d+)\]", nombre)
                if mx and val >= 0.5:
                    i_bus = int(mx.group(1))
                    s_franja = int(mx.group(2))
                    t_taller = int(mx.group(3))
                    asignaciones.append((i_bus, s_franja, t_taller))

        asignaciones.sort(key=lambda tup: tup[0])
        if not asignaciones:
            print("(No se encontraron x[i,s,t] activas en la solución)")
        else:
            for i_bus, s_franja, t_taller in asignaciones:
                print(f"- Autobús {i_bus} -> franja {s_franja}, taller {t_taller}")

    except subprocess.CalledProcessError as e:
        print("Error al ejecutar GLPSOL:")
        print(e.stderr)
def main():
    # Uso: python gen-2.py <input_file> <output_dat>
    if len(sys.argv) < 3:
        print("Uso: python gen-2.py <archivo_entrada> <archivo_salida_dat>")
        sys.exit(1)

    entrada = sys.argv[1]
    salida = sys.argv[2]

    n, m, u, c, o = leer_archivo(entrada)
    escribir_archivo(salida, n, m, u, c, o)
    # Ejecutar y mostrar resultados como en gen-1
    analizar_resultados(salida)


if __name__ == '__main__':
    main()