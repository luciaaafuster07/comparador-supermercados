from socket import *
import json

serverName = 'localhost' # Aqui va la ip, o en su defecto: 'localhost'
serverPort = 12000
clientSocket = socket(AF_INET, SOCK_STREAM) #creación del socket del cliente
clientSocket.connect((serverName,serverPort)) #establecemos conexion TCP con el servidor

print("1 - Comparar cada producto individualmente")
print("2 - Comparar el precio total de la cesta")
opcion = input("Introduce 1 o 2: ")

num_productos = int(input("¿Cuántos productos quieres introducir? "))

lista_compra = []

for i in range(num_productos):
    print()
    print("==============================")
    print(f"PRODUCTO {i+1}")
    print("==============================")

    producto = input("Introduce el producto: ")
    
    excluir = input("¿Hay algo que no quieras? Sepáralo por comas o pulsa Enter: ")
    
    palabras_excluir=[]
    if excluir!="":
        for palabra in excluir.split(","):
            palabras_excluir.append(palabra.strip().lower())
    
    cantidad = input("¿Qué cantidad de envase quieres (luego se preguntará si g, ml o ud)? Pulsa Enter si te da igual: ")
    if cantidad != "":
      cantidad_envase=float(cantidad.replace(",","."))
      unidad_envase_usuario=input("¿En qué unidad? (g, ml o ud): ").lower().strip()
    else:
      cantidad_envase=None
      unidad_envase_usuario=None
        
    lista_compra.append({
            "producto":producto,
            "palabras_excluir":palabras_excluir,
            "cantidad_envase":cantidad_envase,
            "unidad_envase_usuario":unidad_envase_usuario
        })

paquete = {"opcion": opcion, "lista": lista_compra} #construimos un diccionario que contiene toda la información necesaria 
# para que el servidor pueda procesar la petición

#Inicio código con ayuda de IA
message = json.dumps(paquete) #transformamos el diccionario en JSON
bytes_datos = message.encode('utf-8') #transformamos la cadena en bytes
clientSocket.sendall(bytes_datos) #enviamos todos los bytes al servidor mediante la conexion TCP
#Fin código con ayuda de IA

# RECEPCIÓN Y RECONSTRUCCIÓN DEL RESULTADO
#Almacenaremos los fragmentos de datos que vayamos recibiendo del servidor
trozos = [] 

# Esto se hace porque no sabemos la longitud del mensaje y puede superar el límite o llegar en varias llamadas.

while True:
    pedazo = clientSocket.recv(4096)
    if not pedazo: #comprueba si hemos recibido bytes vacios
        break #si hemos recibido bytes vacios termina el bucle
    trozos.append(pedazo) #si hemos recibido datos guardamos el fragmento en la lista

respuesta_json = b"".join(trozos).decode('utf-8')
resultado = json.loads(respuesta_json)

print("\n==============================")
print("          RESULTADOS")
print("==============================")

if opcion == "1":
    for i in range(len(lista_compra)):
        nombre_buscado = lista_compra[i]["producto"].upper()
        grupo_producto = resultado[i]

        print()
        print("===================================")
        print(f"RESULTADO: {nombre_buscado}")
        print("===================================")

        # Caso 1: No se encontró nada
        if len(grupo_producto) == 0:
            print("No se han encontrado productos válidos.")

        # Caso 2: Hay un único producto más barato
        elif len(grupo_producto) == 1:
            producto = grupo_producto[0]
            print(f"Supermercado: {producto['supermercado']}")
            print(f"Producto: {producto['nombre']}")
            print(f"Cantidad del producto: {producto['cantidad_envase']} {producto['unidad_envase']}")
            print(f"Precio por unidad: {producto['precio_unidad']} €/{producto['unidad_precio']}")
            print(f"Precio del producto: {producto['precio']} €")

        # Caso 3: Hay empate entre varios productos
        else:
            print("Hay varios productos con el mismo precio mínimo:\n")
            for producto in grupo_producto:
                print(f"- Supermercado: {producto['supermercado']}")
                print(f"  Producto: {producto['nombre']}")
                print(f"  Cantidad del producto: {producto['cantidad_envase']} {producto['unidad_envase']}")
                print(f"  Precio por unidad: {producto['precio_unidad']} €/{producto['unidad_precio']}")
                print(f"  Precio del producto: {producto['precio']} €\n")

elif opcion == "2":
    cestas_completas = resultado["cestas_completas"]
    cestas_seleccionadas = resultado["cestas_seleccionadas"]
    
# CASO 1: Hay al menos una cesta completa
    if len(cestas_completas) > 0:
        print("\n==============================")
        print("      CESTAS COMPLETAS")
        print("==============================")
        for cesta in cestas_completas:
            print(f"{cesta['supermercado']}: {cesta['total']} €")

        print()
        if len(cestas_seleccionadas) == 1:
            print("==============================")
            print("       CESTA MÁS BARATA")
            print("==============================")
            print(f"Supermercado: {cestas_seleccionadas[0]['supermercado']}")
            print(f"Precio total: {cestas_seleccionadas[0]['total']} €")
            print("Productos: ")
            for producto_cesta in cestas_seleccionadas[0]["mostrar_productos"]:
                print(f"- {producto_cesta['nombre']}: {producto_cesta['precio']} €")
        else:
            print("==============================")
            print("        EMPATE DE CESTAS")
            print("==============================")
            print(f"Precio total: {cestas_seleccionadas[0]['total']} €")
            print("Supermercados:")
            for cesta in cestas_seleccionadas:
                print(f"- {cesta['supermercado']}")
                for producto_cesta in cesta["mostrar_productos"]:
                    print(f"  {producto_cesta['nombre']}: {producto_cesta['precio']} €")

    # CASO 2: Ninguna cesta está completa
    else:
        print("\n==============================")
        print("   NINGUNA CESTA ESTÁ COMPLETA")
        print("==============================")
        for cesta in cestas_seleccionadas:
            print(f"\nSupermercado: {cesta['supermercado']}")
            print(f"Productos encontrados: {cesta['productos']} de {len(lista_compra)}")
            print(f"Precio de la cesta disponible: {cesta['total']} €")
            for producto_cesta in cesta["mostrar_productos"]:
                print(f"- {producto_cesta['nombre']}: {producto_cesta['precio']} €")
            print("Faltan:")
            for producto_faltante in cesta["faltan"]:
                print(f"- {producto_faltante}")
        # Comparación de cestas con los mismos productos faltantes
        ganadoras_grupos = resultado["ganadoras_grupos"]

        for grupo in ganadoras_grupos:

            print()
            print("==========================================")
            print(" COMPARACIÓN DE CESTAS CON LOS MISMOS PRODUCTOS")
            print("==========================================")
            print("Faltan los mismos productos:")

            for producto_faltante in grupo[0]["faltan"]:
                print(f"- {producto_faltante}")

            if len(grupo)==1:
                print(f"Cesta más barata: {grupo[0]['supermercado']}")
                print(f"Precio: {grupo[0]['total']} €")

                print("Productos:")

                for producto_cesta in grupo[0]["mostrar_productos"]:
                    print(f"- {producto_cesta['nombre']}: {producto_cesta['precio']} €")

            else:
                print(f"Empate a {grupo[0]['total']} € entre:")

                for cesta in grupo:
                    print(f"- {cesta['supermercado']}")

                    for producto_cesta in cesta["mostrar_productos"]:
                        print(f"  {producto_cesta['nombre']}: {producto_cesta['precio']} €")



clientSocket.close()
