

def main():
    while True:
        print("\n========================")
        print("          MENÚ          ")
        print("========================")
        print("1. Máximo de una lista")
        print("2. Año bisiesto")
        print("3. Calculadora básica")
        print("4. Salir")
        
        opcion = input("Su opción: ")
        
        if opcion == '1':
            print(" maximo_de_una_lista()")
        elif opcion == '2':
            print("anio_bisiesto()")
        elif opcion == '3':
            print("calculadora_basica()")
        elif opcion == '4':
            print("Saliendo del programa. ¡Hasta luego!")
            break
        else:
            print("Opción inválida. Intente de nuevo.")

if __name__ == "__main__":
    main()