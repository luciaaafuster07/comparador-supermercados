from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import StaleElementReferenceException, TimeoutException, WebDriverException
import time
import json
import re

# Función para normalizar las palabras
def normalizar_palabra(palabra):
    palabra = palabra.lower()
    palabra = palabra.replace("á", "a")
    palabra = palabra.replace("ä", "a")
    palabra = palabra.replace("à", "a")
    palabra = palabra.replace("é", "e")
    palabra = palabra.replace("è", "e")
    palabra = palabra.replace("ë", "e")
    palabra = palabra.replace("í", "i")
    palabra = palabra.replace("ò", "o")
    palabra = palabra.replace("ó", "o")
    palabra = palabra.replace("ö", "o")
    palabra = palabra.replace("ú", "u")
    palabra = palabra.replace("ü", "u")
    palabra = palabra.replace(".", "")
    palabra = palabra.replace(",", "")
    palabra = palabra.replace(":", "")
    palabra = palabra.replace(";", "")
    return palabra


# Función para obtener distintas formas de una palabra
# y tener en cuenta diferencias sencillas entre singular y plural
def formas_palabras(palabra):
    # Primero normalizamos la palabra
    palabra = normalizar_palabra(palabra)
    # Empezamos guardando la palabra original
    formas = [palabra]
    # Si acaba en "s", probamos también sin la última s
    # Ejemplo: galletas -> galleta
    if palabra.endswith("s") and len(palabra) > 3:
        formas.append(palabra[:-1])
    # Si acaba en "es", probamos también quitando "es"
    # Ejemplo: macarrones -> macarron
    if palabra.endswith("es") and len(palabra) > 4:
        formas.append(palabra[:-2])
    return formas


def normalizar_precio_unidad(producto):
        # Si no hay precio por unidad o unidad de medida, no hacemos ninguna conversión
        if producto["precio_unidad"] == None:
            return producto
        if producto["unidad_precio"] == None:
            return producto
        # Limpiamos la unidad
        unidad = producto["unidad_precio"].lower().strip()
        unidad = unidad.replace(".", "") #ejemplo: ud. --> ud
        # Algunos supermercados dan el precio de los huevos por docena.
        # Lo convertimos a precio por unidad.
        if unidad in ["docena", "docenas", "dc", "1 dc", "1 docena"]:
            producto["precio_unidad"] = producto["precio_unidad"] / 12
            producto["unidad_precio"] = "ud"
        # Unificamos las distintas formas de escribir las unidades
        elif unidad in ["u","unidad", "unidades", "ud", "uds"]:
            producto["unidad_precio"] = "ud"
        elif unidad in ["kg", "kilo", "kilos"]:
            producto["unidad_precio"] = "kg"
        elif unidad in ["litro", "litros", "l"]:
            producto["unidad_precio"] = "l"
        # Redondeamos el precio a dos decimales
        producto["precio_unidad"] = round(producto["precio_unidad"], 2)
        return producto


def normalizar_cantidad_envase(cantidad_producto, unidad_original):
        unidad_original=normalizar_palabra(unidad_original)
        if unidad_original  in ["kg", "kilo", "kilos"]:
            cantidad_producto=cantidad_producto*1000
            unidad_envase="g"
        elif unidad_original in ["g", "gr", "gramos","gramo"]:
            unidad_envase="g"
        elif unidad_original in ["litro", "litros", "l"]:
            cantidad_producto=cantidad_producto*1000
            unidad_envase="ml"
        elif unidad_original=="cl":
            cantidad_producto=cantidad_producto*10
            unidad_envase="ml"
        elif unidad_original=="ml":
            unidad_envase="ml"
        elif unidad_original in ["ud","uds","unidad","unidades","capsula","capsulas", 'u']:
            unidad_envase="ud"
        elif unidad_original in ["docena", "docenas", "dc"]:
            cantidad_producto=cantidad_producto*12
            unidad_envase="ud"
        else:
            unidad_envase=unidad_original
        return cantidad_producto, unidad_envase


# Función para calcular el precio por kg, litro o unidad
def calcular_precio_unidad(precio_num, cantidad_producto, unidad_envase):
    if cantidad_producto==None:
        return None, None
    # Gramos -> precio por kg
    if unidad_envase=="g":
        precio_unidad=precio_num/(cantidad_producto/1000)
        unidad_precio="kg"
    # Mililitros -> precio por litro
    elif unidad_envase=="ml":
        precio_unidad=precio_num/(cantidad_producto/1000)
        unidad_precio="l"
    # Unidades -> precio por unidad
    elif unidad_envase=="ud":
        precio_unidad=precio_num/cantidad_producto
        unidad_precio="ud"
    else:
        precio_unidad=None
        unidad_precio=None
    if precio_unidad!=None:
        precio_unidad=round(precio_unidad,2)
    return precio_unidad, unidad_precio


def preparar_busqueda(producto):
    palabras=producto.split()
    resultado=[]
    for palabra in palabras:
        if "|" in palabra:
            opciones=palabra.split("|")
            resultado.append(opciones[0])
        else:
            resultado.append(palabra)
    return " ".join(resultado) #une las palabras con espacios


def producto_valido(busqueda, nombre_producto, palabras_excluir):
    # Palabras de la búsqueda que no hace falta que aparezcan en el nombre del producto
    palabras_no_significativas=["de","del","el","los","la","las","con","y","para"]
    # Guardamos las distintas formas de cada palabra del nombre del producto
    palabras_nombre_producto=[]
    for palabra in nombre_producto.split():
        palabras_nombre_producto.append(formas_palabras(palabra))
    # COMPROBAMOS LAS PALABRAS O FRASES QUE EL USUARIO QUIERE EXCLUIR
    for exclusion in palabras_excluir:
        # Separamos la exclusión por palabras
        palabras_exclusion=exclusion.split()
        # Suponemos inicialmente que toda la exclusión aparece
        exclusion_aparece=True
        for palabra_excluir in palabras_exclusion:
            opciones_excluir=formas_palabras(palabra_excluir)
            palabra_aparece=False
            # Buscamos esa palabra dentro del nombre del producto
            for opciones_nombre in palabras_nombre_producto:
                for opcion in opciones_excluir:
                    if opcion in opciones_nombre:
                        palabra_aparece=True
                        break
                if palabra_aparece:
                    break
            # Si una de las palabras de la exclusión no aparece,
            # entonces la frase completa no aparece
            if palabra_aparece==False:
                exclusion_aparece=False
                break
        # Si aparecen todas las palabras de la exclusión, descartamos el producto
        if exclusion_aparece:
            return False
    # Guardamos las palabras importantes de la búsqueda
    palabras_busqueda=[]
    for palabra in busqueda.split():
        # Si el usuario escribe varias opciones separadas por |,
        # consideramos válido que aparezca cualquiera de ellas
        alternativas=palabra.split("|")
        opciones_validas=[]
        for alternativa in alternativas:
            alternativa=normalizar_palabra(alternativa)
            # No añadimos palabras poco significativas
            if alternativa not in palabras_no_significativas:
                opciones_validas.extend(formas_palabras(alternativa))
        # Guardamos juntas todas las alternativas válidas
        if len(opciones_validas)>0:
            palabras_busqueda.append(opciones_validas)
    # Comprobamos que todas las palabras importantes de la búsqueda aparezcan
    for opciones_validas in palabras_busqueda:
        aparece=False
        # Buscamos si alguna de las formas posibles aparece en el nombre del producto
        for opciones_nombre in palabras_nombre_producto:
            for opcion in opciones_validas:
                if opcion in opciones_nombre:
                    aparece=True
                    break
            if aparece:
                break
        # Si una palabra importante no aparece, descartamos el producto
        if aparece==False:
            return False
    # Si ha pasado todos los filtros, consideramos válido el producto
    return True



"""# **Supermercados**"""
    # CONSUM
def supermercado_consum(producto, palabras_excluir, cantidad_envase, unidad_envase_usuario):
    """producto = lo que busca el usuario
    palabras_excluir = palabras que no quiere que estén en el producto
    """
    driver=webdriver.Chrome()
    driver.get("https://tienda.consum.es/es")
    # Inicio código con ayuda de IA
    # Tras varias búsquedas tenía que poner time.sleep(50) y claude me dió está solución (por entonces no lo habíamos visto):
    # WebDriverWait permite esperar a que aparezcan elementos de la página antes de intentar utilizarlos
    wait=WebDriverWait(driver,20)
    # Fin código con ayuda de IA
    # Aceptar cookies
    try:
        cookies=wait.until(EC.element_to_be_clickable((By.ID,"onetrust-accept-btn-handler")))
        cookies.click()
    # Si no aparece el botón de cookies, continuamos igualmente (no suele pasar)
    except:
        pass

    # Buscar el producto, con reintentos por si la web nos devuelve al inicio al buscar el producto
    producto_busqueda=preparar_busqueda(producto)
    corto=WebDriverWait(driver,5)
    encontrado=False

    for intento in range(4):
        try:
            wait.until(EC.invisibility_of_element_located((By.CLASS_NAME,"tol-skeleton__slot")))
            # Abrir el buscador
            search_box=wait.until(EC.presence_of_element_located((By.ID,"txtSearch")))
            driver.execute_script("arguments[0].click();",search_box)

            # Escribir el producto y pulsar ENTER
            search_box_2=wait.until(EC.element_to_be_clickable((By.ID,"search")))
            search_box_2.click()
            search_box_2.send_keys(producto_busqueda)
            search_box_2.send_keys(Keys.ENTER)

            # Comprobar que se ha buscado de verdad
            corto.until(EC.url_contains("/s/"))
            encontrado=True
            break

        except (TimeoutException,StaleElementReferenceException, WebDriverException):
            # La web nos devolvió al inicio: volvemos a intentarlo
            driver.get("https://tienda.consum.es/es")

    # Si tras los reintentos no se ha podido buscar, devolvemos lista vacía
    if not encontrado:
        driver.quit()
        return []

    # Esperamos a que carguen los nombres y los precios de los productos
    try:
        wait.until(EC.visibility_of_all_elements_located((By.CLASS_NAME,"product-info-name--container")))
        wait.until(EC.visibility_of_all_elements_located((By.CLASS_NAME,"product-info-price.widget-product__field--price")))

    # Si no aparece ningún producto (búsqueda sin resultados), devolvemos lista vacía
    except TimeoutException:
        driver.quit()
        return []

    # Lista donde guardaremos los productos encontrados
    productos_consum=[]

    # Obtenemos los nombres de los productos encontrados
    productos=driver.find_elements(By.CLASS_NAME,"product-info-name--container")

    # Obtenemos los precios de los productos encontrados
    precios=driver.find_elements(By.CLASS_NAME,"product-info-price.widget-product__field--price")

    # se usa zip para recorrer a la vez cada producto y su precio correspondiente
    for p, pe in zip(productos,precios):

        # Consum devuelve una linea con toda la información y por ello la dividimos con split para obtener los distintos aspectos. El precio también
        # pero solo hace falta por si hubiera ofertas porque aparecen dos precios
        nombre=p.text.strip().split("\n")
        precio=pe.text.strip().split("\n")

        # Necesitamos al menos dos líneas para obtener correctamente el nombre
        if len(nombre)<2:
            continue

        # Juntamos las dos primeras líneas para formar el nombre del producto
        #try gabriela
        if len(nombre)==2:        #Caso por si es fruta/verdura/etc y no tiene marca, solo nombre producto y precio
            nombre_producto=nombre[0]
        else:  #Y si si tiene cogemos todo
            nombre_producto=nombre[0]+" "+nombre[1]


        try:
            partes_nombre=nombre_producto.split()
            unidad_original=partes_nombre[-1].lower()

            if unidad_original == 'u':
                unidad_original = 'ud'
                                            #comprobamos la unidad
            if unidad_original == 'gr':
                unidad_original = 'g'

            # Caso de un pack, por ejemplo: "6 x 1 L"
            if len(partes_nombre)>=4 and partes_nombre[-3].lower()=="x":
                num_envases=float(partes_nombre[-4].replace(",","."))
                cantidad_individual=float(partes_nombre[-2].replace(",","."))
                cantidad_producto=num_envases*cantidad_individual

            else:
                cantidad_producto=float(partes_nombre[-2].replace(",","."))  #si no es un pack no hacemos nada

            if unidad_original=="dc":
                cantidad_producto=float(round(cantidad_producto*12))
                unidad_original="ud"


            # Normalizamos la cantidad y la unidad del envase
            cantidad_producto, unidad_envase=normalizar_cantidad_envase(
                cantidad_producto,
                unidad_original)

        # Si no podemos obtener la cantidad del nombre, la dejamos como no disponible
        except:
            cantidad_producto=None
            unidad_envase=None

        # FILTRO CANTIDAD
        if cantidad_envase != None:
            # Si el usuario ha indicado cantidad pero no sabemos la del producto, lo descartamos
            if cantidad_producto==None:
                continue

            # Si la cantidad no coincide con la que pide el usuario, lo descartamos
            if cantidad_producto!=cantidad_envase:
                continue

            # Si la unidad tampoco coincide, lo descartamos
            if unidad_envase!=unidad_envase_usuario:
                continue



        # FILTRO DE RELEVANCIA
        if producto_valido(producto,nombre_producto,palabras_excluir)==False:
            continue

        # Si no hemos podido obtener ningún precio, descartamos el producto
        if len(precio)==0:
            continue

        # Convertimos el precio del producto a número
        precio_texto=precio[-1] #cogemos el ultimo de la cadena precio por si es una oferta para coger el precio rebajado
        precio_texto=precio_texto.replace("€","")
        precio_texto=precio_texto.replace(",",".")
        precio_texto=precio_texto.strip()

        precio_num=float(precio_texto)

        # PRECIO POR UNIDAD
        #caso fruta/verdura/etc
        if len(nombre)== 2:
            unidad=nombre[1]

            try:
                # Obtenemos el número que aparece antes del símbolo €
                precio_unidad_texto=unidad.split("€")[0]
                precio_unidad_texto=precio_unidad_texto.replace(",",".")
                precio_unidad_texto=precio_unidad_texto.strip()
                precio_unidad=float(precio_unidad_texto)

                # Obtenemos la unidad que aparece después de /
                if "/" in unidad:
                    unidad_precio=unidad.split("/")[1].strip().lower()
                    unidad_precio=unidad_precio.split()[-1]
                else:
                    unidad_precio=None

            # Si el formato es distinto al esperado, no guardamos precio por unidad
            except:
                precio_unidad=None
                unidad_precio=None

        #caso normal
        elif len(nombre)>2:
            unidad=nombre[2]

            try:
                # Obtenemos el número que aparece antes del símbolo €
                precio_unidad_texto=unidad.split("€")[0]
                precio_unidad_texto=precio_unidad_texto.replace(",",".")
                precio_unidad_texto=precio_unidad_texto.strip()
                precio_unidad=float(precio_unidad_texto)

                # Obtenemos la unidad que aparece después de /
                if "/" in unidad:
                    unidad_precio=unidad.split("/")[1].strip().lower()
                    unidad_precio=unidad_precio.split()[-1]
                else:
                    unidad_precio=None

            # Si el formato es distinto al esperado, no guardamos precio por unidad
            except:
                precio_unidad=None
                unidad_precio=None

        else:
            precio_unidad=None
            unidad_precio=None


        # Guardamos la información del producto tras normalizarla
        variable_dic = {
            "supermercado":"CONSUM",
            "nombre":nombre_producto,
            "precio":precio_num,
            "precio_unidad":precio_unidad,
            "unidad_precio":unidad_precio,
            "cantidad_envase":cantidad_producto,
            "unidad_envase": unidad_envase
        }

        var_normalizada_dic = normalizar_precio_unidad(variable_dic)
        productos_consum.append(var_normalizada_dic)

        # Paramos cuando tengamos 5 productos que hayan pasado todos los filtros
        if len(productos_consum)==5:
            break

    driver.quit()

    return productos_consum

# MERCADONA

# Inicio código generado con ayuda de IA: para expresiones regulares
# Mercadona puede escribir el formato del producto de distintas formas.
def formato(texto):
    """
    Esta función intenta obtener la cantidad total y la unidad original del producto.
    """
    # Caso de un pack, por ejemplo:
    # "6 briks x 1 L"
    # "4 unidades x 125 g"
    patron_pack=r"(\d+)\s*\w*\.?\s*x\s*(\d+[.,]?\d*)\s*(kg|g|l|cl|ml)\b"

    resultado=re.search(patron_pack,texto,re.IGNORECASE)

    if resultado:
        num_envases=int(resultado.group(1))
        cantidad_individual=float(resultado.group(2).replace(",","."))
        unidad_original=resultado.group(3).lower()
        cantidad_producto=num_envases*cantidad_individual
        return cantidad_producto,unidad_original

    # Caso de un solo envase, por ejemplo:
    # "500 g" o "1,5 L"
    patron_envase=r"(\d+[.,]?\d*)\s*(kg|g|l|cl|ml)\b"
    resultado=re.search(patron_envase,texto,re.IGNORECASE)

    if resultado:
        cantidad_producto=float(resultado.group(1).replace(",","."))
        unidad_original=resultado.group(2).lower()
        return cantidad_producto,unidad_original

    # Media docena
    if re.search(r"media docena",texto,re.IGNORECASE):
        return 6,"ud"

    # Una docena
    if re.search(r"docena",texto,re.IGNORECASE):
        return 12,"ud"

    # Si aparece un número de unidades
    resultado=re.search(r"(\d+)",texto)

    if resultado:
        cantidad_producto=int(resultado.group(1))
        return cantidad_producto,"ud"

    # Si no hemos podido reconocer el formato
    return None
# Fin código generado con ayuda de IA

def supermercado_mercadona(producto, palabras_excluir, cantidad_envase, unidad_envase_usuario):
    """ producto = lo que busca el usuario
    palabras_excluir = palabras que no quiere que estén en el producto
    cantidad_envase = cantidad que quiere el usuario. Si no especifica ninguna, vale None
    unidad_envase_usuario = unidad que quiere el usuario: g, ml o ud
    """
    driver=webdriver.Chrome()
    driver.get("https://www.mercadona.es/")
    # Creamos una espera máxima de 20 segundos para que Selenium espere a que los elementos estén disponibles
    wait=WebDriverWait(driver,20)
    # Aceptar cookies
    cookies=wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR,"button.ui-button.ui-button--default.ui-button--tertiary.ui-button--positive")))
    cookies.click()
    time.sleep(1)

    # Código postal
    # Inicio código generado con ayuda de IA
    cod_postal=wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR,"input[aria-label='Código postal']")))
    # Fin código generado con ayuda de IA
    cod_postal.click()
    cod_postal.send_keys("46008")

    # Confirmamos el código postal
    cod_postal_send=wait.until(EC.element_to_be_clickable((By.CLASS_NAME,"postal-code-form__button")))
    cod_postal_send.click()
    time.sleep(1)

    # Buscador
    buscador=wait.until(EC.element_to_be_clickable((By.ID,"search")))
    buscador.click()

    # Preparamos la búsqueda para que si el usuario ha puesto alternativas con | solo se envíe una al buscador
    producto_busqueda=preparar_busqueda(producto)
    buscador.send_keys(producto_busqueda)
    buscador.send_keys(Keys.ENTER)

    # Lista donde guardaremos los productos encontrados
    productos_mercadona=[]

    # Inicio código con ayuda de IA:
    # Si Mercadona no encuentra productos o las tarjetas no llegan a aparecer, evitamos que el programa dé error
    try:
        tarjetas=wait.until(EC.visibility_of_all_elements_located((By.CLASS_NAME,"product-cell")))
    except:
        driver.quit()
        return []
    # Fin código con ayuda de IA

    # Recorremos las tarjetas de los productos
    for tarjeta in tarjetas:
        # Nombre del producto
        nombre=tarjeta.find_element(By.CLASS_NAME,"product-cell__description-name").text.strip()
        # FILTRO DE RELEVANCIA
        # Comprobamos que el producto contiene las palabras que busca el usuario
        # y que no contiene ninguna palabra excluida
        if producto_valido(producto,nombre,palabras_excluir)==False:
            continue

        # Precio del producto
        precios=tarjeta.find_elements(By.CLASS_NAME,"product-price__unit-price")

        # Si la tarjeta no tiene precio, la descartamos
        if len(precios)==0:
            continue

        precio=precios[0].text.strip()

        # Convertimos el precio a número
        precio=precio.replace("€","")
        precio=precio.replace(",",".")
        precio=precio.strip()
        precio_num=float(precio)

        # Inicio código con ayuda de IA: (IA utilizada para solucionar el problema de que en la tarjeta hay varios textos con la clase footnote1-r y
        #queremos seleccionar el de la cantidad)
        # Mercadona utiliza la clase footnote1-r en varios textos de la tarjeta.
        # Uno puede indicar "Tarro", "Bote", "Paquete", etc. y otro contiene la cantidad real.
        # Por eso buscamos todos los elementos con esa clase.
        cantidades=tarjeta.find_elements(By.CLASS_NAME,"footnote1-r")

        # Inicialmente suponemos que no hemos encontrado una cantidad válida
        datos=None

        # Recorremos los textos encontrados hasta localizar uno que formato() pueda interpretar
        for cantidad in cantidades:
            # Obtenemos el texto, por ejemplo "Tarro", "570 g" o "6 briks x 1 L"
            texto_cantidad=cantidad.text.strip()
            # Intentamos obtener cantidad y unidad con la función formato()
            datos_posibles=formato(texto_cantidad)
            # Si formato() ha reconocido el texto, guardamos los datos y dejamos de buscar
            if datos_posibles!=None:
                datos=datos_posibles
                break

        # Fin código con ayuda de IA

        # Si hemos podido obtener la cantidad del producto
        if datos!=None:
            # formato() devuelve cantidad y unidad original
            cantidad_producto=datos[0]
            unidad_original=datos[1]
            # Normalizamos la cantidad igual que en DIA y Eroski
            # Por ejemplo, 1 kg pasa a 1000 g y 1 L pasa a 1000 ml
            cantidad_producto,unidad_envase=normalizar_cantidad_envase(cantidad_producto,unidad_original)
            # Calculamos el precio por kg, litro o unidad
            precio_unidad,unidad_precio=calcular_precio_unidad(precio_num,cantidad_producto,unidad_envase)

        else:
            # Si no hemos podido obtener la cantidad, dejamos estos datos como no disponibles
            cantidad_producto=None
            unidad_envase=None
            precio_unidad=None
            unidad_precio=None

        # FILTRO POR CANTIDAD
        # Solo se aplica si el usuario ha indicado una cantidad concreta
        if cantidad_envase!=None:
            # Si no conocemos la cantidad del producto, no podemos comprobar el filtro y lo descartamos
            if cantidad_producto==None:
                continue
            # Si la cantidad no coincide con la solicitada por el usuario, lo descartamos
            if cantidad_producto!=cantidad_envase:
                continue
            # Si la unidad tampoco coincide, lo descartamos
            if unidad_envase!=unidad_envase_usuario:
                continue

        # Guardamos la información del producto
        productos_mercadona.append({
            "supermercado":"MERCADONA",
            "nombre":nombre,
            "precio":precio_num,
            "precio_unidad":precio_unidad,
            "unidad_precio":unidad_precio,
            "cantidad_envase":cantidad_producto,
            "unidad_envase":unidad_envase
        })

        # Paramos cuando tengamos 5 productos que hayan pasado todos los filtros
        if len(productos_mercadona)==5:
            break
    driver.quit() # Cerramos Chrome
    return productos_mercadona # Devolvemos la lista de productos encontrados

# DIA
def supermercado_dia(producto, palabras_excluir, cantidad_envase, unidad_envase_usuario):

    """
    producto = lo que busca el usuario
    palabras_excluir = palabras que no quiere que estén en el producto
    cantidad_envase = cantidad que quiere el usuario. Si no especifica ninguna, vale None
    """
    driver=webdriver.Chrome()
    driver.get("https://www.dia.es/")
    driver.implicitly_wait(0.5)

    # Aceptar cookies
    time.sleep(2)
    cookies=WebDriverWait(driver,15).until(EC.element_to_be_clickable((By.ID,"onetrust-accept-btn-handler")))
    cookies.click()

    """
    AYUDA DE IA
    Se utilizó ChatGPT ya que con la versión previa de localizar el buscador mediante el atributo clase y posteriormente hacer
    un click, a veces Selenium no conseguía hacer correctamente el click sobre el buscador de Dia o intentaba interactuar con
    él, aunque este no estuviera disponible.
    Por lo que la IA propuso utilizar WebDriverWait junto con element_to_be_clickable para esperar a que el buscador de DIA estuviera
    disponible antes de interactuar con él.
    Además, también propuso usar try/except, de forma que primero se intenta realizar un click normal, como nosotras planteamos
    desde un principio y, si falla, se realiza click mediante JavaScript como alternativa.
    """

    # Buscador
    buscador=WebDriverWait(driver,10).until(EC.element_to_be_clickable((By.CLASS_NAME,"dia-search__bar")))

    try:
        buscador.click()
    except:
        driver.execute_script("arguments[0].click();",buscador)

    """FIN DE AYUDA CON IA"""
    time.sleep(1)

    # A veces, después de hacer click en el buscador de DIA, nos daba un StaleElementReferenceException porque la
    # página actualizaba el elemento y Selenium seguía teniendo guardada la referencia anterior.
    # Por eso volvemos a localizar el buscador antes de seguir utilizándolo.
    # El buscador se localiza de la misma manera que antes
    buscador=WebDriverWait(driver,10).until(EC.element_to_be_clickable((By.CLASS_NAME,"dia-search__bar")))

    producto_busqueda=preparar_busqueda(producto)
    buscador.clear()
    buscador.send_keys(producto_busqueda)

    time.sleep(5)

    # Lista donde guardaremos los productos encontrados
    productos_dia=[]

    # Buscamos las tarjetas de los productos
    tarjetas=driver.find_elements(By.CLASS_NAME,"search-product-card")

    for tarjeta in tarjetas:

        """
        AYUDA DE IA
        Se utilizó ChatGPT porque a veces DIA actualizaba una tarjeta mientras Selenium la estaba leyendo y aparecía
        StaleElementReferenceException.
        La IA nos propuso utilizar un try/except para que, si ocurre, se salte esa tarjeta y continúe con las siguientes, evitando
        que se detenga toda la búsqueda.
        El código no ha sido realizado por IA, solo la idea de hacer try/except
        """

        try:
            # Comprobamos si el producto es patrocinado
            patrocinado=tarjeta.find_elements(By.CLASS_NAME,"search-product-card__sponsored")

            if len(patrocinado)>0:
                continue

            # Nombre del producto
            nombres=tarjeta.find_elements(By.CLASS_NAME,"search-product-card__product-name")

            # Precio del producto
            precios=tarjeta.find_elements(By.CLASS_NAME,"search-product-card__active-price")

            # Precio por unidad
            precio_por_unidad=tarjeta.find_elements(By.CLASS_NAME,"search-product-card__price-per-unit")


            # Si existe nombre y precio del producto
            if len(nombres)>0 and len(precios)>0:

                nombre=nombres[0].text

                # FILTRO DE RELEVANCIA
                if producto_valido(producto,nombre,palabras_excluir)==False:
                    continue

                """AYUDA DE IA
                Se ha utilizado ChatGPT ya que al intentar obtener el precio con .text, en algunas ocasiones Selenium devolvía
                una cadena vacía aunque el precio apareciera en la página.
                La IA nos propuso utilizar get_attribute("textContent") para acceder directamente al texto contenido en el
                elemento.
                """
                precio=precios[0].get_attribute("textContent").strip()
                """FIN DE AYUDA CON IA"""


                # obtenemos la cantidad y unidad del envase a partir del nombre del producto
                try:
                    partes_nombre=nombre.split() #separar el nombre del producto
                    unidad_original=partes_nombre[-1].lower() #unidad del nombre del producto

                    # Caso de un pack, por ejemplo: "6 x 1 L"
                    if len(partes_nombre)>=4 and partes_nombre[-3].lower()=="x":
                        num_envases=float(partes_nombre[-4].replace(",","."))
                        cantidad_individual=float(partes_nombre[-2].replace(",","."))
                        cantidad_producto=num_envases*cantidad_individual
                    else:
                        cantidad_producto=float(partes_nombre[-2].replace(",","."))


                    # Normalizamos la cantidad y la unidad del envase
                    cantidad_producto, unidad_envase=normalizar_cantidad_envase(cantidad_producto,unidad_original)


                # Si no podemos obtener la cantidad del nombre, la dejamos como no disponible
                except:
                    # Si en Dia no termina el nombre del producto con cantidad + unidad y falla el código
                    cantidad_producto=None
                    unidad_envase=None



                # FILTRO POR CANTIDAD
                if cantidad_envase!=None:

                    # Si el usuario ha indicado cantidad pero no sabemos la del producto, lo descartamos
                    if cantidad_producto==None:
                        continue

                    # Si la cantidad no coincide con la que pide el usuario, lo descartamos
                    if cantidad_producto!=cantidad_envase:
                        continue

                    # Si la unidad no coincide con la que pide el usuario, lo descartamos
                    if unidad_envase!=unidad_envase_usuario:
                        continue


                # Obtenemos el precio por unidad
                if len(precio_por_unidad)>0:
                    texto_precio_unidad=precio_por_unidad[0].get_attribute("textContent").strip()

                    if texto_precio_unidad=="":
                        texto_precio_unidad="No disponible"

                else:
                    texto_precio_unidad="No disponible"


                # Convertimos el precio del producto a número
                precio_num=float(precio.replace("€","").replace(",",".").strip())

                # Convertimos también el precio por unidad a número
                if texto_precio_unidad!="No disponible":
                    texto_limpio=texto_precio_unidad.replace("(","").replace(")","")

                    precio_unidad=texto_limpio.split("€")[0]
                    precio_unidad=float(precio_unidad.replace(",",".").strip())
                    unidad_precio=texto_limpio.split("/")[1].lower()

                else:
                    precio_unidad=None
                    unidad_precio=None


                # Guardamos la información del producto
                productos_dia.append({
                    "supermercado":"DIA",
                    "nombre":nombre,
                    "precio":precio_num,
                    "precio_unidad":precio_unidad,
                    "unidad_precio":unidad_precio,
                    "cantidad_envase":cantidad_producto,
                    "unidad_envase":unidad_envase
                })


                # Paramos cuando tengamos 5 productos que hayan pasado todos los filtros
                if len(productos_dia)==5:
                    break


        except StaleElementReferenceException:
            continue


    driver.quit()

    return productos_dia

#EROSKI
def supermercado_eroski(producto, palabras_excluir, cantidad_envase, unidad_envase_usuario):

    """
    producto = lo que busca el usuario
    palabras_excluir = palabras que no quiere que estén en el producto
    cantidad_envase = cantidad que quiere el usuario. Si no especifica ninguna, vale None
    """

    driver=webdriver.Chrome()
    driver.get("https://supermercado.eroski.es/")
    driver.implicitly_wait(0.5)

    # Aceptar cookies
    time.sleep(5)
    cookies=driver.find_element(By.ID,"onetrust-accept-btn-handler")
    cookies.click()

    # Buscador
    buscador=driver.find_element(By.ID,"searchTerm")
    buscador.click()
    producto_busqueda=preparar_busqueda(producto)
    buscador.send_keys(producto_busqueda)

    """Ayuda de IA
    Se utilizó ChatGPT porque al intentar pulsar el botón "Ver todo" de Eroski, en algunas ocasiones Selenium
    encontraba el elemento pero no conseguía hacer click correctamente sobre él.
    La IA nos propuso utilizar WebDriverWait junto con presence_of_element_located para esperar hasta que el botón
    apareciera en la página antes de interactuar con él y, una vez localizado, realizar el click mediante JavaScript
    como alternativa al click normal.
    """
    ver_todo=WebDriverWait(driver,10).until(EC.presence_of_element_located((By.CLASS_NAME,"search-button")))

    # Click en "Ver todo" mediante JavaScript porque el click normal a veces daba problemas
    driver.execute_script("arguments[0].click();",ver_todo)
    """Fin de ayuda de IA"""

    time.sleep(5)

    # Lista donde guardaremos los productos encontrados
    productos_eroski=[]

    # Buscamos las tarjetas de los productos
    tarjetas=driver.find_elements(By.CLASS_NAME,"product-item-lineal")

    # Esta lista solo tendrá productos que no sean patrocinados
    tarjetas_validas=[]

    for tarjeta in tarjetas:
        clases=tarjeta.get_attribute("class")

        if "criteoItem" not in clases:
            tarjetas_validas.append(tarjeta)

    # Recorremos las tarjetas que no son patrocinadas
    for tarjeta in tarjetas_validas:

        # Nombre del producto
        nombres=tarjeta.find_elements(By.CLASS_NAME,"product-title-link")

        # Precio del producto
        precios=tarjeta.find_elements(By.CLASS_NAME,"price-offer-now")

        # Precio por unidad
        precio_por_unidad=tarjeta.find_elements(By.CLASS_NAME,"quantity-text")

        # Si existe nombre y precio del producto
        if len(nombres)>0 and len(precios)>0:
            nombre=nombres[0].get_attribute("textContent").strip()

            # FILTRO DE RELEVANCIA
            if producto_valido(producto,nombre,palabras_excluir)==False:
                continue

            precio=precios[0].text.strip()


            try:
                """AYUDA DE IA
                Se utilizó ChatGPT para obtener la información almacenada en el atributo "data-metrics" del producto.
                Este atributo contiene los datos en formato JSON, así que, la IA nos propuso utilizar json.loads() para
                convertirlo a un diccionario de Python y poder acceder al campo "item_name"
                """
                datos=nombres[0].get_attribute("data-metrics")
                datos_json=json.loads(datos)
                nombre_json=datos_json["ecommerce"]["items"][0]["item_name"]

                """FIN AYUDA DE IA"""

                partes_nombre=nombre_json.split()
                unidad_original=partes_nombre[-1].lower()
                cantidad_texto=partes_nombre[-2].replace(",",".")

                # Caso de un pack, por ejemplo "6x1"
                if "x" in cantidad_texto.lower():

                    partes_cantidad=cantidad_texto.lower().split("x")
                    num_envases=float(partes_cantidad[0])
                    cantidad_individual=float(partes_cantidad[1])

                    cantidad_producto=num_envases*cantidad_individual
                else:
                    cantidad_producto=float(cantidad_texto)

                # Normalizamos la cantidad y unidad del envase
                cantidad_producto, unidad_envase=normalizar_cantidad_envase(cantidad_producto,unidad_original)

            except:
                cantidad_producto=None
                unidad_envase=None


            # FILTRO POR CANTIDAD
            if cantidad_envase!=None:

                if cantidad_producto==None:
                    continue

                if cantidad_producto!=cantidad_envase:
                    continue

                if unidad_envase!=unidad_envase_usuario:
                    continue


            # Convertimos el precio del producto a número
            precio_num=float(precio.replace("€","").replace(",",".").strip())

            # Si Eroski muestra el precio por unidad, lo utilizamos
            if len(precio_por_unidad)>0 and precio_por_unidad[0].text.strip()!="":

                unidad=precio_por_unidad[0].text.strip()
                unidad_precio=unidad.split(" A ")[0].split()[1].lower()

                precio_unidad=unidad.split(" A ")[1]
                precio_unidad=precio_unidad.replace("€","")
                precio_unidad=float(precio_unidad.replace(",",".").strip())
                precio_unidad=round(precio_unidad,2)

            # Si Eroski no muestra el precio por unidad, lo calculamos
            else:
                precio_unidad, unidad_precio=calcular_precio_unidad(precio_num,cantidad_producto, unidad_envase)

            # Guardamos la información del producto
            productos_eroski.append({
                "supermercado":"EROSKI",
                "nombre":nombre,
                "precio":precio_num,
                "precio_unidad":precio_unidad,
                "unidad_precio":unidad_precio,
                "cantidad_envase":cantidad_producto,
                "unidad_envase":unidad_envase
            })

            # Paramos cuando tengamos 5 productos que hayan pasado todos los filtros
            if len(productos_eroski)==5:
                break

    driver.quit()

    return productos_eroski


# AMAZON: Version usando CSS_SELECTOR EN VEZ DE XPATH (VA MÁS RÁPIDA)
# Código de Yalda -- Amazon

def supermercado_amazon(producto, palabras_excluir, cantidad_envase, unidad_envase_usuario):
    """ producto = lo que busca el usuario
    palabras_excluir = palabras que no quiere que estén en el producto
    cantidad_envase = cantidad que quiere el usuario. Si no especifica ninguna, vale None
    unidad_envase_usuario = unidad que quiere el usuario: g, ml o ud
    """

    driver=webdriver.Chrome()
    driver.get("https://www.amazon.es/fresh")
    driver.implicitly_wait(3)

    # Aceptar cookies
    aceptar=driver.find_elements(By.ID,"sp-cc-accept")

    if len(aceptar)>0:
        aceptar[0].click()

    """AYUDA DE IA 
    Se utilizó Microsoft Copilot para proponer el uso de WebDriverWait
    junto con condiciones como presence_of_element_located y element_to_be_clickable.
    Estas herramientas permiten que Selenium espere a que los elementos estén
    disponibles antes de interactuar con ellos, resultando más robusto y eficiente
    que utilizar únicamente tiempos de espera fijos mediante time.sleep().
    Esta técnica se utiliza en varios puntos del código para asegurar que los
    elementos de Amazon Fresh estén disponibles antes de interactuar con ellos.
    """

    # Cambiar dirección
    cambiar_direccion=WebDriverWait(driver,10).until(
        EC.presence_of_element_located((By.ID,"glow-ingress-line2"))
    )

    # Ayuda de IA:
    # Se utilizó Microsoft Copilot para proponer el uso de
    # JavaScript, ya que el click normal de Selenium no abría
    # correctamente la ventana de cambio de dirección.
    driver.execute_script("arguments[0].click();",cambiar_direccion)
    # Fin ayuda IA

    time.sleep(2)

    # Introducir código postal
    buscador_cp=WebDriverWait(driver,10).until(
        EC.element_to_be_clickable((By.ID,"GLUXZipUpdateInput"))
    )

    buscador_cp.clear()
    buscador_cp.send_keys("46001")
    buscador_cp.send_keys(Keys.ENTER)

    time.sleep(3)

    # Ayuda de IA:
    # Se utilizó Microsoft Copilot para proponer el uso de un bloque
    # try/except que permitiera gestionar posibles incidencias durante
    # la confirmación de la dirección sin interrumpir la ejecución
    # del programa.
    try:
        boton_done=WebDriverWait(driver,5).until(
            EC.element_to_be_clickable((By.NAME,"glowDoneButton"))
        )
        boton_done.click()

    except TimeoutException:
        pass

    # Fin ayuda IA
    time.sleep(2)

    # Buscador
    buscador=WebDriverWait(driver,20).until(
        EC.element_to_be_clickable((By.ID,"twotabsearchtextbox"))
    )

    producto_busqueda=preparar_busqueda(producto)

    buscador.clear()
    buscador.send_keys(producto_busqueda)
    buscador.send_keys(Keys.ENTER)

    time.sleep(5)

    productos_amazon=[]

    # Buscar todas las tarjetas de productos mediante CSS_SELECTOR
    # Los selectores CSS suelen ser más rápidos que XPath porque los navegadores están optimizados para trabajar con ellos de forma nativa al aplicar
    # los estilos de las páginas web. En cambio, las expresiones XPath requieren un procesamiento adicional para recorrer e interpretar la estructura del DOM.
    # Aunque la diferencia suele ser pequeña en búsquedas simples, cuando se realizan muchas búsquedas sobre numerosos elementos, como ocurre en nuestro           # código de Amazon,  el uso de CSS puede reducir el tiempo de ejecución y hacer que el scraping sea más eficiente.
    tarjetas=driver.find_elements(
        By.CSS_SELECTOR,
        "div[data-component-type='s-search-result']"
    )

    # Quitamos los productos patrocinados
    tarjetas_validas=[]

    for tarjeta in tarjetas:

        texto_tarjeta=tarjeta.text.lower()

        if "sponsored" not in texto_tarjeta and "patrocinado" not in texto_tarjeta:
            tarjetas_validas.append(tarjeta)

    # Recorremos las tarjetas válidas
    for elemento in tarjetas_validas:

        try:
            # Ayuda de IA:
            # Se utilizó Microsoft Copilot para revisar la obtención del título
            # de los productos. En algunos casos una parte del título solo mostraba
            # la marca, mientras que otra contenía información importante como la
            # cantidad o el formato del envase. Por ello, se propuso unir todos los
            # textos encontrados para obtener el nombre completo del producto.
            titulos=elemento.find_elements(By.TAG_NAME,"h2")
            partes_titulo=[]

            for t in titulos:

                texto=t.text.strip()

                if texto and texto not in partes_titulo:
                    partes_titulo.append(texto)

            titulo=" ".join(partes_titulo)
            # Fin ayuda IA

            # FILTRO DE RELEVANCIA
            # Comprobamos que el producto contiene las palabras que busca el usuario
            # y que no contiene ninguna palabra excluida
            if producto_valido(producto,titulo,palabras_excluir)==False:
                continue

            # PRECIO
            precio_entero=elemento.find_element(
                By.CLASS_NAME,"a-price-whole"
            ).text

            precio_decimal=elemento.find_element(
                By.CLASS_NAME,"a-price-fraction"
            ).text

            # Ayuda de IA:
            # Se utilizó Microsoft Copilot para proponer el uso de re.sub() para
            # eliminar los caracteres no numéricos del precio y facilitar su
            # conversión a un valor numérico.
            euros=re.sub(r"\D","",precio_entero)
            centimos=re.sub(r"\D","",precio_decimal)
            # Fin ayuda IA

            precio_num=float(euros+"."+centimos)

            # CANTIDAD DEL PRODUCTO
            cantidad_producto=None
            unidad_envase=None

            # Normalizamos el título convirtiéndolo en minúsculas y eliminando tildes y signos de puntuación innecesarios.
            titulo_minusculas=normalizar_palabra(titulo)

            """AYUDA DE IA
            Se utilizó Microsoft Copilot para revisar y perfeccionar
            las expresiones regulares empleadas en este bloque, adaptándolas a los
            distintos formatos de cantidad utilizados por Amazon Fresh y
            facilitando la extracción de cantidades y unidades de los productos.
            """

            # Primero comprobamos si el título contiene un formato de pack, por ejemplo "6 x 200 ml" o "12 x 100 g".
            cantidad_pack=re.search(
                r"(\d+(?:[.,]\d+)?)\s*x\s*(\d+(?:[.,]\d+)?)\s*(kg|g|l|ml|units?|count|unidad|unidades|ud|uds|capsula|capsulas)",
                titulo_minusculas
            )

            if cantidad_pack:

                # Obtenemos el número de envases y la cantidad de cada uno.
                num_envases=float(cantidad_pack.group(1).replace(",",".")) 
                cantidad_individual=float(cantidad_pack.group(2).replace(",", "."))

                # Calculamos la cantidad total del producto.
                cantidad_producto=num_envases*cantidad_individual

                # Guardamos la unidad detectada.
                unidad_envase=cantidad_pack.group(3)

            else:
                # Si no es un pack, buscamos formatos simples como: "1 l", "500 g", "750 ml" o "20 unidades".
                coincidencias=re.findall(
                    r"(\d+(?:[.,]\d+)?)\s*(kg|g|ml|l|units?|count|unidad|unidades|ud|uds|capsula|capsulas)",
                    titulo_minusculas
                )

                if coincidencias:
                    # Utilizamos la última coincidencia encontrada porque, en muchos títulos de Amazon, la cantidad del producto
                    # suele aparecer al final. Además, pueden existir otros números en el nombre relacionados con la marca, la
                    # variedad o el formato comercial que no representan realmente la cantidad del envase.
                    cantidad_producto=float(coincidencias[-1][0].replace(",",".")) 
                    unidad_envase=coincidencias[-1][1]

            # Normalizamos cantidad
            if cantidad_producto is not None and unidad_envase is not None:

                cantidad_producto,unidad_envase=normalizar_cantidad_envase(
                    cantidad_producto,
                    unidad_envase
                )

            # FILTRO POR CANTIDAD
            if cantidad_envase is not None:

                if cantidad_producto is None or unidad_envase is None:
                    continue

                if unidad_envase!=unidad_envase_usuario:
                    continue

                if cantidad_producto!=cantidad_envase:
                    continue

            # PRECIO POR UNIDAD
            precio_unidad=None
            unidad_precio=None

            # Buscamos los elementos span de la tarjeta
            elementos_precio=elemento.find_elements(
                By.CSS_SELECTOR,"span"
            )

            # Comprobamos cuáles contienen el símbolo €
            for el in elementos_precio:

                # Normalizamos el texto eliminando saltos de línea, espacios innecesarios y convirtiéndolo a minúsculas.
                texto=el.text.replace("\n"," ").strip().lower()

                if "€" not in texto:
                    continue

                # Buscamos formatos como: "1,75 €/l", "2,40 €/kg", "0,30 €/ud"
                coincidencia=re.search(
                    r"(\d+(?:[.,]\d+)?)\s*€\s*/\s*([a-záéíóú]+)",
                    texto
                )

                if coincidencia:
                    # Extraemos el valor numérico del precio por unidad.
                    precio_unidad=float(coincidencia.group(1).replace(",","."))

                    # Extraemos la unidad asociada al precio.
                    unidad_precio=coincidencia.group(2)

                    # Una vez encontrada una coincidencia válida,
                    # dejamos de buscar en el resto de elementos.
                    break

            # Guardamos la información del producto
            producto_amazon={
                "supermercado":"AMAZON FRESH",
                "nombre":titulo,
                "precio":precio_num,
                "precio_unidad":precio_unidad,
                "unidad_precio":unidad_precio,
                "cantidad_envase":cantidad_producto,
                "unidad_envase":unidad_envase
            }

            # Normalizamos el precio por unidad para que todas las unidades
            # (kg, g, L, ml, etc.) tengan un formato homogéneo
            producto_amazon=normalizar_precio_unidad(producto_amazon)

            # Si Amazon no proporciona el precio por unidad,
            # lo calculamos manualmente a partir del precio total
            # y de la cantidad del envase
            if producto_amazon["precio_unidad"]==None:

                precio_unidad,unidad_precio=calcular_precio_unidad(
                    producto_amazon["precio"],
                    producto_amazon["cantidad_envase"],
                    producto_amazon["unidad_envase"]
                )

                # Guardamos el precio por unidad calculado
                producto_amazon["precio_unidad"]=precio_unidad
                producto_amazon["unidad_precio"]=unidad_precio

            # Añadimos el producto procesado a la lista de resultados
            productos_amazon.append(producto_amazon)

            # Finalizamos la búsqueda cuando ya se han obtenido
            # los 5 productos solicitados
            if len(productos_amazon)==5:
                break

        except Exception as e:
            # Si ocurre algún error al procesar un producto,
            # mostramos el error y continuamos con el siguiente
            print("Error al procesar el producto:",e)

    driver.quit()

    return productos_amazon


# seleccionar producto más barato de cada super
def seleccionar_producto_menor_precio(lista):
    productos_con_precio=[]
    for producto in lista:
        if producto["precio_unidad"]!=None:
            productos_con_precio.append(producto)
    if len(productos_con_precio)==0:
        return []
    precio_min=productos_con_precio[0]["precio_unidad"]
    productos=[productos_con_precio[0]]
    for i in range(1,len(productos_con_precio)):
        if productos_con_precio[i]["precio_unidad"]<precio_min:
            precio_min=productos_con_precio[i]["precio_unidad"]
            productos=[productos_con_precio[i]]
        elif productos_con_precio[i]["precio_unidad"]==precio_min:
            productos.append(productos_con_precio[i])
    return productos



def comparador_precios(supermercado_dia, supermercado_eroski, supermercado_consum, supermercado_mercadona, supermercado_amazon, producto, palabras_excluir, cantidad_envase, unidad_envase_usuario):

    productos_dia=supermercado_dia(producto,palabras_excluir,cantidad_envase,unidad_envase_usuario)
    productos_eroski=supermercado_eroski(producto,palabras_excluir,cantidad_envase,unidad_envase_usuario)
    productos_consum=supermercado_consum(producto, palabras_excluir, cantidad_envase, unidad_envase_usuario)
    productos_mercadona=supermercado_mercadona(producto,palabras_excluir,cantidad_envase,unidad_envase_usuario)
    productos_amazon=supermercado_amazon(producto,palabras_excluir,cantidad_envase,unidad_envase_usuario)

    # Normalizamos precios por unidad
    for prod in productos_dia:
        normalizar_precio_unidad(prod)
    for prod in productos_eroski:
        normalizar_precio_unidad(prod)
    for prod in productos_consum:
        normalizar_precio_unidad(prod)
    for prod in productos_mercadona:
        normalizar_precio_unidad(prod)
    for prod in productos_amazon:
        normalizar_precio_unidad(prod)


    # Seleccionamos el producto más barato dentro de cada supermercado
    productos_menor_precio_dia=seleccionar_producto_menor_precio(productos_dia)
    productos_menor_precio_eroski=seleccionar_producto_menor_precio(productos_eroski)
    productos_menor_precio_consum=seleccionar_producto_menor_precio(productos_consum)
    productos_menor_precio_mercadona=seleccionar_producto_menor_precio(productos_mercadona)
    productos_menor_precio_amazon=seleccionar_producto_menor_precio(productos_amazon)

    # Juntamos los productos ganadores de cada supermercado
    productos_ganadores=[]
    productos_ganadores+=productos_menor_precio_dia
    productos_ganadores+=productos_menor_precio_eroski
    productos_ganadores+=productos_menor_precio_consum
    productos_ganadores+=productos_menor_precio_mercadona
    productos_ganadores+=productos_menor_precio_amazon

    # Seleccionamos el más barato entre todos los supermercados
    productos_mas_baratos=seleccionar_producto_menor_precio(productos_ganadores)

    return productos_mas_baratos



def comparar_cesta(lista_compra, supermercado_dia, supermercado_eroski, supermercado_consum, supermercado_mercadona, supermercado_amazon):
    #variable coste total de cada lista de cada supermercado
    total_dia=0
    total_eroski=0
    total_consum=0
    total_mercadona=0
    total_amazon=0

    #variable boolena para chequear si la cesta está completa
    cesta_dia_completa=True
    cesta_eroski_completa=True
    cesta_consum_completa=True
    cesta_mercadona_completa=True
    cesta_amazon_completa=True

    #listas para almacenar productos que faltan en cada supermercado
    faltan_dia=[]
    faltan_eroski=[]
    faltan_consum=[]
    faltan_mercadona=[]
    faltan_amazon=[]

    #Listas para almacenar los productos de cada cesta
    productos_cesta_dia=[]
    productos_cesta_eroski=[]
    productos_cesta_consum=[]
    productos_cesta_mercadona=[]
    productos_cesta_amazon=[]

    for producto in lista_compra: #para cada producto en la lista de la compra
        #lista de los primeros 5 productos seleccionados en cada supermercado
        productos_dia=supermercado_dia(producto["producto"],producto["palabras_excluir"],producto["cantidad_envase"],producto["unidad_envase_usuario"])
        productos_eroski=supermercado_eroski(producto["producto"],producto["palabras_excluir"],producto["cantidad_envase"],producto["unidad_envase_usuario"])
        productos_consum=supermercado_consum(producto["producto"],producto["palabras_excluir"],producto["cantidad_envase"],producto["unidad_envase_usuario"])
        productos_mercadona=supermercado_mercadona(producto["producto"],producto["palabras_excluir"],producto["cantidad_envase"],producto["unidad_envase_usuario"])
        productos_amazon=supermercado_amazon(producto["producto"],producto["palabras_excluir"],producto["cantidad_envase"],producto["unidad_envase_usuario"])

        # Normalizamos los precios por unidad de cada lista
        for prod in productos_dia:
            normalizar_precio_unidad(prod)
        for prod in productos_eroski:
            normalizar_precio_unidad(prod)
        for prod in productos_consum:
            normalizar_precio_unidad(prod)
        for prod in productos_mercadona:
            normalizar_precio_unidad(prod)
        for prod in productos_amazon:
            normalizar_precio_unidad(prod)

        # DIA
        # cogemos el producto o productos más baratos de la lista
        productos_baratos_dia=seleccionar_producto_menor_precio(productos_dia)

        # si la lista está vacía no hay ningún producto y por ende la lista no puede estar completa
        if len(productos_baratos_dia)==0:
            cesta_dia_completa=False
            faltan_dia.append(producto["producto"]) # añadimos el producto que falta

        else: #si no está vacía coge el primer producto más barato
            producto_dia=productos_baratos_dia[0]

            for i in range(1,len(productos_baratos_dia)): #si hay varios productos con el mismo precio por unidad cogemos el que menor precio por envase tenga
                if productos_baratos_dia[i]["precio"]<producto_dia["precio"]:
                    producto_dia=productos_baratos_dia[i]

            total_dia+=producto_dia["precio"] #sumamos el precio total
            productos_cesta_dia.append({"nombre": producto_dia["nombre"], "precio": producto_dia["precio"]})

        # Es igual para el resto de supermercados
        # EROSKI
        productos_baratos_eroski=seleccionar_producto_menor_precio(productos_eroski)
        if len(productos_baratos_eroski)==0:
            cesta_eroski_completa=False
            faltan_eroski.append(producto["producto"])
        else:
            producto_eroski=productos_baratos_eroski[0]
            for i in range(1,len(productos_baratos_eroski)):
                if productos_baratos_eroski[i]["precio"]<producto_eroski["precio"]:
                    producto_eroski=productos_baratos_eroski[i]
            total_eroski+=producto_eroski["precio"]
            productos_cesta_eroski.append({"nombre": producto_eroski["nombre"], "precio": producto_eroski["precio"]})

        # CONSUM
        productos_baratos_consum=seleccionar_producto_menor_precio(productos_consum)
        if len(productos_baratos_consum)==0:
            cesta_consum_completa=False
            faltan_consum.append(producto["producto"])
        else:
            producto_consum=productos_baratos_consum[0]
            for i in range(1,len(productos_baratos_consum)):
                if productos_baratos_consum[i]["precio"]<producto_consum["precio"]:
                    producto_consum=productos_baratos_consum[i]
            total_consum+=producto_consum["precio"]
            productos_cesta_consum.append({"nombre": producto_consum["nombre"], "precio": producto_consum["precio"]})

        # MERCADONA
        productos_baratos_mercadona=seleccionar_producto_menor_precio(productos_mercadona)
        if len(productos_baratos_mercadona)==0:
            cesta_mercadona_completa=False
            faltan_mercadona.append(producto["producto"])
        else:
            producto_mercadona=productos_baratos_mercadona[0]
            for i in range(1,len(productos_baratos_mercadona)):
                if productos_baratos_mercadona[i]["precio"]<producto_mercadona["precio"]:
                    producto_mercadona=productos_baratos_mercadona[i]
            total_mercadona+=producto_mercadona["precio"]
            productos_cesta_mercadona.append({"nombre": producto_mercadona["nombre"], "precio": producto_mercadona["precio"]})

        # AMAZON
        productos_baratos_amazon=seleccionar_producto_menor_precio(productos_amazon)
        if len(productos_baratos_amazon)==0:
            cesta_amazon_completa=False
            faltan_amazon.append(producto["producto"])
        else:
            producto_amazon=productos_baratos_amazon[0]
            for i in range(1,len(productos_baratos_amazon)):
                if productos_baratos_amazon[i]["precio"]<producto_amazon["precio"]:
                    producto_amazon=productos_baratos_amazon[i]
            total_amazon+=producto_amazon["precio"]
            productos_cesta_amazon.append({"nombre": producto_amazon["nombre"], "precio": producto_amazon["precio"]})


    # Redondeamos
    total_dia=round(total_dia,2)
    total_eroski=round(total_eroski,2)
    total_consum=round(total_consum,2)
    total_mercadona=round(total_mercadona,2)
    total_amazon=round(total_amazon,2)

    # Guardamos las cestas completas
    cestas_completas=[]
    if cesta_dia_completa:
        cestas_completas.append({"supermercado":"DIA","total":total_dia, "mostrar_productos":productos_cesta_dia})
    if cesta_eroski_completa:
        cestas_completas.append({"supermercado":"EROSKI","total":total_eroski, "mostrar_productos":productos_cesta_eroski})
    if cesta_consum_completa:
        cestas_completas.append({"supermercado":"CONSUM","total":total_consum, "mostrar_productos":productos_cesta_consum})
    if cesta_mercadona_completa:
        cestas_completas.append({"supermercado":"MERCADONA","total":total_mercadona, "mostrar_productos":productos_cesta_mercadona})
    if cesta_amazon_completa:
        cestas_completas.append({"supermercado":"AMAZON","total":total_amazon, "mostrar_productos":productos_cesta_amazon})

    # SI HAY ALGUNA CESTA COMPLETA
    if len(cestas_completas)>0:
    
        # Ahora buscamos la cesta más barata
        precio_min=cestas_completas[0]["total"]
        cestas_mas_baratas=[cestas_completas[0]]

        for i in range(1,len(cestas_completas)):
            if cestas_completas[i]["total"]<precio_min:
                precio_min=cestas_completas[i]["total"]
                cestas_mas_baratas=[cestas_completas[i]]
            elif cestas_completas[i]["total"]==precio_min:
                cestas_mas_baratas.append(cestas_completas[i])

        return {"cestas_completas": cestas_completas,
                "cestas_seleccionadas": cestas_mas_baratas}


    # SI NINGUNA CESTA ESTÁ COMPLETA
    # Obtenemos el numero de productos encontrados
    productos_encontrados_dia=len(lista_compra)-len(faltan_dia)
    productos_encontrados_eroski=len(lista_compra)-len(faltan_eroski)
    productos_encontrados_consum=len(lista_compra)-len(faltan_consum)
    productos_encontrados_mercadona=len(lista_compra)-len(faltan_mercadona)
    productos_encontrados_amazon=len(lista_compra)-len(faltan_amazon)

    max_productos=productos_encontrados_dia  # cogemos dia arbitrariamente y vamos comparando para ver que cesta tiene más

    if productos_encontrados_eroski>max_productos:
        max_productos=productos_encontrados_eroski
    if productos_encontrados_consum>max_productos:
        max_productos=productos_encontrados_consum
    if productos_encontrados_mercadona>max_productos:
        max_productos=productos_encontrados_mercadona
    if productos_encontrados_amazon>max_productos:
        max_productos=productos_encontrados_amazon

    # Guardamos solo las cestas que tienen el máximo número de productos
    cestas_mas_completas=[]

    if productos_encontrados_dia==max_productos:
        cestas_mas_completas.append({"supermercado":"DIA","total":total_dia,"productos":productos_encontrados_dia,"faltan":faltan_dia,"mostrar_productos":productos_cesta_dia})

    if productos_encontrados_eroski==max_productos:
        cestas_mas_completas.append({"supermercado":"EROSKI","total":total_eroski,"productos":productos_encontrados_eroski,"faltan":faltan_eroski,"mostrar_productos":productos_cesta_eroski})

    if productos_encontrados_consum==max_productos:
        cestas_mas_completas.append({"supermercado":"CONSUM","total":total_consum,"productos":productos_encontrados_consum,"faltan":faltan_consum,"mostrar_productos":productos_cesta_consum})

    if productos_encontrados_mercadona==max_productos:
        cestas_mas_completas.append({"supermercado":"MERCADONA","total":total_mercadona,"productos":productos_encontrados_mercadona,"faltan":faltan_mercadona,"mostrar_productos":productos_cesta_mercadona})

    if productos_encontrados_amazon==max_productos:
        cestas_mas_completas.append({"supermercado":"AMAZON","total":total_amazon,"productos":productos_encontrados_amazon,"faltan":faltan_amazon,"mostrar_productos":productos_cesta_amazon})

    # Comparamos precios solo si faltan exactamente los mismos productos
    # para hacer grupos
    grupos_comparables=[]

    for cesta in cestas_mas_completas:
        grupo_encontrado=False
        # Para cada cesta mira los grupos comparables que existen
        for grupo in grupos_comparables:
            if sorted(cesta["faltan"])==sorted(grupo[0]["faltan"]): # si a ese super le falta lo mismo que al grupo lo añade al grupo
                grupo.append(cesta)
                grupo_encontrado=True
                break

        if grupo_encontrado==False:
            grupos_comparables.append([cesta]) # si no crea un nuevo grupo

    # Lista para almacenar las ganadoras de cada grupo
    ganadoras_grupos=[]

    # Solo mostramos comparación si hay al menos dos cestas
    # con los mismos productos faltantes
    for grupo in grupos_comparables:

        if len(grupo)>1:
            precio_min=grupo[0]["total"]
            cestas_mas_baratas=[grupo[0]]

            for i in range(1,len(grupo)):
                if grupo[i]["total"]<precio_min:
                    precio_min=grupo[i]["total"]
                    cestas_mas_baratas=[grupo[i]]

                elif grupo[i]["total"]==precio_min:
                    cestas_mas_baratas.append(grupo[i])

            ganadoras_grupos.append(cestas_mas_baratas)
    # diccionario creado para devolver todos los resultados
    return {"cestas_completas": [],
            "cestas_seleccionadas": cestas_mas_completas,
            "ganadoras_grupos": ganadoras_grupos}
    