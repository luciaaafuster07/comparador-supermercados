from socket import * #importa los elementos del módulo socket que nos permiten establecer
#una conexión entre progamas a través de la red
from proyecto_atd_bueno import *
import json

serverPort = 12000 #número de puerto
serverSocket = socket(AF_INET,SOCK_STREAM) #se crea socket del servidor, objeto que nos permite establecer comunicación a través de la red.
#AF_INET --> Utilizamos direcciones IPv4
#Sock_stream --> utilizamos TCP
serverSocket.bind(('',serverPort)) #asocia el socket a una dirección local y a un puerto
serverSocket.listen(1) #socket en modo escucha para que pueda recibir solicitudes de conexión de los clientes, indicando cuantos procesos admite en cola
print ('The server is ready to receive')

""" el servidor debe estar disponible para recibir peticiones continuamente
    se utiliza un bucle para que cuando se termine de atender una petición vuelva al
    principio del bucle para esperar otra conexión"""
while True:
    """espera hasta que un cliente establece conexión con el servidor, mientras que no
    #haya ningún cliente que se conecte, el programa se queda esperando en esa instrucción
    #y no continúa ejecutando las siguientes lineas"""
    connectionSocket, addr = serverSocket.accept()
    #connectionSocket es el socket utilizado para comunicarnos con el cliente conectado
    #addr es la direccion IP y puerto del cliente
    
    bytes_data = connectionSocket.recv(8192) #recibe datos enviados por el cliente a través de la conexion TCP
    #8192 indica el número máximo de bytes que podemos recibir por llamada
    string_json = bytes_data.decode('utf-8') #transforma los bytes recibidos en una cadena de texto utilizando la
    #codificación UTF-8.
    mensaje_restaurado = json.loads(string_json) #interpreta el texto en formato JSON y lo transforma en la estructura de datos
    #de Python correspondiente (diccionario o lista).

    modifiedMessage = super_funcion(mensaje_restaurado["opcion"], mensaje_restaurado["lista"])
    message = json.dumps(modifiedMessage) #transformamos el resultado en JSON
    connectionSocket.sendall(message.encode('utf-8')) #enviamos el resultado al cliente
    #sendall para no perder ningun dato en el envio
    connectionSocket.close() #cerramos el socket utilizado para comunicarnos con el cliente que acabamos de atender
