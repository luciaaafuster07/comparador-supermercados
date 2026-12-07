
# Comparador de precios de supermercados

Proyecto de la asignatura Adquisición y Transmisión de Datos (ATD) de 2º del Grado en Ciencia de Datos de la Universitat Politècnica de València (UPV).

## Descripción del proyecto

El objetivo del proyecto es desarrollar un programa que permita comparar los precios de productos de diferentes supermercados, facilitando al usuario la búsqueda de las opciones más económicas.

La adquisición de datos se realiza mediante web scraping con Selenium y la transmisión de datos mediante una arquitectura cliente-servidor, utilizando sockets TCP y el formato JSON.

## Supermercados

- DIA
- Eroski
- Consum
- Mercadona
- Amazon Fresh

## Funcionalidades

El programa ofrece dos opciones:

- **Opción 1:** comparación individual de productos para encontrar los de menor precio por unidad entre los diferentes supermercados.
- **Opción 2:** comparación de cestas de la compra para encontrar la opción más económica, teniendo en cuenta tanto las cestas completas como las incompletas.

Además, el usuario puede especificar la cantidad del envase, excluir determinadas palabras de la búsqueda e introducir términos alternativos.

## Estructura del repositorio

- `funciones_auxiliares.py`: contiene las funciones de extracción, filtrado, normalización y comparación de productos.
- `proyecto_atd_bueno.py`: contiene la función principal que gestiona las dos opciones del programa.
- `servidor.ipynb`: recibe y procesa las peticiones del cliente.
- `cliente.ipynb`: permite al usuario introducir los productos y visualizar los resultados.

## Ejecución del programa

1. Descargar los archivos del repositorio y guardarlos en la misma carpeta.
2. Ejecutar el notebook `servidor.ipynb`.
3. Ejecutar el notebook `cliente.ipynb` sin detener el servidor.
4. Seleccionar una de las dos opciones e introducir los productos deseados.
5. Esperar a que el programa muestre los resultados de la comparación.

Si el cliente y el servidor se ejecutan en el mismo ordenador, se utiliza `localhost`. Si se ejecutan en ordenadores diferentes, se debe configurar en el cliente la dirección IP del servidor.

## Autoras

- Yalda Alinajaddan Vafaierad
- Lucía Fuster Carrascosa
- Gabriela Pamos Monteagudo
- Edurne Sánchez Pérez
