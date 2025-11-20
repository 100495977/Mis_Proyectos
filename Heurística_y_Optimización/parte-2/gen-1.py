#!/usr/bin/env python3
import sys
import subprocess
import re

def leer_archivo(ruta):
    with open(ruta, 'r') as archivo:
        # Ignorar líneas vacías, comentarios (líneas que empiezan por '#') y posibles espacios
        lines = []
        for l in archivo:
            s = l.strip()
            if s == '' or s.startswith('#'):
                continue
            lines.append(s)

    # 1) "n m" 
    # 2) "kd kp"
    # 3) lista d (m valores)
    # 4) lista p (m valores)
    if len(lines) < 4:
        raise ValueError(f"El archivo {ruta} no tiene el formato esperado (se necesitan 4 líneas con datos: 'n m', 'kd kp', lista d, lista p).")

    # Línea 1: n m
    parts = lines[0].split()
    if len(parts) != 2:
        raise ValueError("La primera línea debe contener exactamente dos enteros: n m")
    n = int(parts[0])
    m = int(parts[1])

    # Línea 2: kd kp
    parts = lines[1].split()
    if len(parts) != 2:
        raise ValueError("La segunda línea debe contener exactamente dos números: kd kp")
    kd = float(parts[0])
    kp = float(parts[1])

    # Línea 3: d (m valores)
    d = list(map(int, lines[2].split()))
    # Línea 4: p (m valores)
    p = list(map(int, lines[3].split()))

    return n, m, kd, kp, d, p

def escribir_archivo(ruta, n, m, kd, kp, d, p):
    # Validaciones básicas
    if len(d) != m or len(p) != m:
        raise ValueError(f"Las listas d y p deben tener longitud m ({m}). d tiene {len(d)}, p tiene {len(p)}")

    with open(ruta, 'w') as f:
        f.write("data;\n\n")

        # Conjuntos
        autobuses = ' '.join(str(i) for i in range(1, m+1))
        franjas = ' '.join(str(i) for i in range(1, n+1))
        f.write(f"set AUTOBUSES := {autobuses};\n")
        f.write(f"set FRANJAS := {franjas};\n\n")

        # Parámetros escalares
        f.write(f"param kd := {kd};\n")
        f.write(f"param kp := {kp};\n\n")

        # Parámetros indexados
        f.write("param d :=\n")
        for i, val in enumerate(d, start=1):
            f.write(f" {i} {val}\n")
        f.write(";\n\n")

        f.write("param p :=\n")
        for i, val in enumerate(p, start=1):
            f.write(f" {i} {val}\n")
        f.write(";\n\n")



        f.write("end;\n")


def analizar_resultados(dat_path):
    try:
        resultado = subprocess.run(['glpsol', '-m', 'parte2-1.mod', '-d', dat_path, '-o', '/dev/stdout'],
                                   capture_output=True, text=True, check=True)
        contenido = resultado.stdout
        # Extraer valor objetivo
        valor_obj = re.search(r"Objective:\s+\w+\s+=\s+([0-9\-\.e]+)", contenido)
        valor_objetivo = valor_obj.group(1) if valor_obj else "No encontrado"

        # Extraer variables y restricciones del resumen
        var_match = re.search(r"Columns:\s+(\d+)", contenido)
        rest_match = re.search(r"Rows:\s+(\d+)", contenido)
        num_vars = int(var_match.group(1)) if var_match else 0
        num_rest = int(rest_match.group(1)) if rest_match else 0

        print(f"Valor óptimo de la función objetivo: {valor_objetivo}")
        print(f"Número total de variables de decisión: {num_vars}")
        print(f"Número total de restricciones: {num_rest}")
        print("\nAsignaciones óptimas:")

        # Extraer la sección de columnas (variables) línea a línea
        asignaciones = {}
        lineas = contenido.splitlines()
        comienzo_datos = None
        for indice, L in enumerate(lineas):
            if 'No.' in L and 'Column name' in L:
                comienzo_datos = indice + 1
                break
        if comienzo_datos is not None:
            for L in lineas[comienzo_datos:]:
                s = L.strip()
                # Si encuentro línea vacía o línea de fin de sección, salgo
                if s == '':
                    break
                # Si encuentro este tipo de línea, salgo
                if s.startswith('Integer feasibility') or s.startswith('KKT.'):
                    break
                # Salto el separador de líneas y voy a la siguiente linea, por eso el continue
                if set(s) <= set('- '):
                    continue
                # Creo listas con los valores de la línea
                partes = s.split()
                if len(partes) < 3:
                    continue
                # ejemplo: ['1', 'x[1,1]', '*', '0', '0', '1']
                # Nombre es x[1,1] o y[1]
                nombre = partes[1]

                actividad = partes[3]
                try:
                    val = float(actividad)
                except:
                    continue
                # match para ver si es x[i,j] o y[i]
                mx = re.match(r'x\[(\d+),(\d+)\]', nombre)
                my = re.match(r'y\[(\d+)\]', nombre)
                if mx:
                    i_bus = int(mx.group(1)); j = int(mx.group(2))
                    if val >= 0.5:
                        asignaciones[i_bus] = j
                elif my:
                    i_bus = int(my.group(1))
                    if val >= 0.5:
                        asignaciones[i_bus] = None

        # Mostrar ordenado por número de autobús
        for autob in sorted(asignaciones.keys()):
            franja = asignaciones[autob]
            if franja is None:
                print(f"- Autobús {autob} sin asignar")
            else:
                print(f"- Autobús {autob} asignado a franja {franja}")
    except subprocess.CalledProcessError as e:
        print("Error al ejecutar GLPSOL:")
        print(e.stderr)

def main():
    # Uso: python gen-1.py <input_file> [output_dat]
    if len(sys.argv) < 2:
        print("Uso: python gen-1.py <archivo_entrada> [archivo_salida_dat]")
        sys.exit(1)

    entrada = sys.argv[1]
    salida = sys.argv[2] if len(sys.argv) >= 3 else 'parte2-1.dat'

    n, m, kd, kp, d, p = leer_archivo(entrada)
    escribir_archivo(salida, n, m, kd, kp, d, p)
    analizar_resultados(salida)


if __name__ == '__main__':
    main()
