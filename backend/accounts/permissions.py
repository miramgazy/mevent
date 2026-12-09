from rest_framework import permissions

class IsAdminUserRole(permissions.BasePermission):
    """
    Разрешение, дающее доступ только пользователям с ролью admin.
    """

    def has_permission(self, request, view):
        print("=== PERMISSION CHECK ===")
        print("Authenticated:", request.user.is_authenticated)
        print("User:", request.user)
        print("Role:", getattr(request.user, 'role', None))
        return bool(request.user and request.user.is_authenticated and request.user.role == 'admin')

class IsSuperAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user and request.user.is_superuser
