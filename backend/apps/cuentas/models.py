"""Corredores, roles y usuarios (DER de PI). Cambios en este archivo: solo el Scrum Master."""
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models


class Corredor(models.Model):
    rut = models.CharField(max_length=12, unique=True)
    razon_social = models.CharField(max_length=200)
    activo = models.BooleanField(default=True)

    class Meta:
        db_table = "corredor"

    def __str__(self):
        return self.razon_social


class Rol(models.Model):
    # Valores esperados: "administrador", "corredor", "auditor"
    nombre = models.CharField(max_length=50, unique=True)
    descripcion = models.CharField(max_length=200, blank=True)

    class Meta:
        db_table = "rol"

    def __str__(self):
        return self.nombre


class UsuarioManager(BaseUserManager):
    def create_user(self, email, rut, nombre, password=None, **extra):
        if not email:
            raise ValueError("El correo es obligatorio")
        usuario = self.model(email=self.normalize_email(email), rut=rut, nombre=nombre, **extra)
        usuario.set_password(password)
        usuario.save(using=self._db)
        return usuario

    def create_superuser(self, email, rut, nombre, password=None, **extra):
        rol, _ = Rol.objects.get_or_create(
            nombre="administrador", defaults={"descripcion": "Administrador Nuam"}
        )
        extra.setdefault("rol", rol)
        extra["is_superuser"] = True
        return self.create_user(email, rut, nombre, password, **extra)


class Usuario(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField(unique=True)
    rut = models.CharField(max_length=12, unique=True)
    nombre = models.CharField(max_length=150)
    rol = models.ForeignKey(Rol, on_delete=models.PROTECT, related_name="usuarios")
    # Opcional: hay usuarios de Nuam (administrador, auditor) que no pertenecen a una corredora.
    corredor = models.ForeignKey(
        Corredor, null=True, blank=True, on_delete=models.PROTECT, related_name="usuarios"
    )
    activo = models.BooleanField(default=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["rut", "nombre"]
    objects = UsuarioManager()

    class Meta:
        db_table = "usuario"

    @property
    def is_active(self):
        return self.activo

    @property
    def is_staff(self):
        return self.is_superuser or self.rol.nombre == "administrador"

    def __str__(self):
        return self.email
