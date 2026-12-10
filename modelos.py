from abc import ABC


class Usuario(ABC):

    def __init__(self, id_usuario, nombre, apellido, email, telefono, fecha_registro, rut=None):
        self.id = id_usuario
        self.rut = rut
        self.nombre = nombre
        self.apellido = apellido
        self.email = email
        self.telefono = telefono
        self.fecha_registro = fecha_registro

    @property
    def nombre_completo(self):
        return f"{self.nombre} {self.apellido}"


class Paciente(Usuario):

    def __init__(self, id_usuario, nombre, apellido, email, telefono, fecha_registro,
                 direccion, fecha_nacimiento, historial_medico, prevision, rut=None):
        super().__init__(id_usuario, nombre, apellido, email, telefono, fecha_registro, rut=rut)
        self.direccion = direccion
        self.fecha_nacimiento = fecha_nacimiento
        self.historial_medico = historial_medico
        self.prevision = prevision


class Doctor(Usuario):

    def __init__(self, id_usuario, nombre, apellido, email, telefono, fecha_registro, especialidad, rut=None):
        super().__init__(id_usuario, nombre, apellido, email, telefono, fecha_registro, rut=rut)
        self.especialidad = especialidad


class CitaMedica(ABC):

    def __init__(self, id_cita, fecha, hora, estado, id_paciente=None, id_doctor=None,
                 paciente=None, doctor=None, especialidad=None, codigo_ticket=None,
                 motivo="", motivo_cancelacion="", recordatorio_enviado=0):
        self.id_cita = id_cita
        self.codigo_ticket = codigo_ticket
        self.fecha = fecha
        self.hora = hora
        self.motivo = motivo
        self.motivo_cancelacion = motivo_cancelacion
        self.estado = estado
        self.recordatorio_enviado = recordatorio_enviado
        self.id_paciente = id_paciente
        self.id_doctor = id_doctor
        self.paciente = paciente
        self.doctor = doctor
        self.especialidad = especialidad
        self.pago = None


class Pago(ABC):

    def __init__(self, id_pago, monto, fecha, metodo, estado, id_cita=None):
        self.id_pago = id_pago
        self.monto = monto
        self.fecha = fecha
        self.metodo = metodo
        self.estado = estado
        self.id_cita = id_cita