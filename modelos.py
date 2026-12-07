from abc import ABC, abstractmethod

class Usuario(ABC):

    def __init__(self, id_usuario, nombre, apellido, email, telefono, fecha_registro):
        self.id = id_usuario
        self.nombre = nombre
        self.apellido = apellido
        self.email = email
        self.telefono = telefono
        self.fecha_registro = fecha_registro

class Paciente(Usuario):

    def __init__(self, id_usuario, nombre, apellido, email, telefono, fecha_registro, direccion, fecha_nacimiento, historial_medico, prevision):
        super().__init__(id_usuario, nombre, apellido, email, telefono, fecha_registro)
        self.direccion = direccion
        self.fecha_nacimiento = fecha_nacimiento
        self.historial_medico = historial_medico
        self.prevision = prevision

class Doctor(Usuario):

    def __init__(self, id_usuario, nombre, apellido, email, telefono, fecha_registro, especialidad):
        super().__init__(id_usuario, nombre, apellido, email, telefono, fecha_registro)
        self.especialidad = especialidad

class CitaMedica(ABC):

    def __init__(self, id_cita, fecha, hora, estado):
        self.id_cita = id_cita
        self.fecha = fecha
        self.hora = hora
        self.estado = estado

class Pago(ABC):

    def __init__(self, id_pago, monto, fecha, metodo, estado):
        self.id_pago = id_pago
        self.monto = monto
        self.fecha = fecha
        self.metodo = metodo
        self.estado = estado