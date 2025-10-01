# Guía de Instalación de Librerías para el Proyecto de Criptografía

Para que el código de inicio de sesión y mensajes funcione correctamente, es necesario instalar las siguientes librerías:

1. **cryptography**
    - Descripción: Proporciona herramientas para cifrar y descifrar datos.
    - Instalación:
      ```sh
      pip install cryptography
      ```

2. **pycryptodome**
    - Descripción: Una biblioteca de criptografía de bajo nivel que incluye algoritmos de cifrado y funciones hash.
    - Instalación:
      ```sh
      pip install pycryptodome
      ```

3. **bcrypt**
    - Descripción: Una biblioteca para el hashing de contraseñas.
    - Instalación:
      ```sh
      pip install bcrypt
      ```
No es necesaria la instalación de ninguna base de datos porque hemos decidido utilizar Json files para guardar los datos
