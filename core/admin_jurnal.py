"""Admin'da fuqaro ma'lumotini ochish ham ko'rish jurnaliga yoziladi."""
from . import jurnal


class JurnalMixin:
    """`jurnal_fuqarosi(obj)` — yozuv qaysi fuqaroga tegishli ekanini qaytaradi."""

    def jurnal_fuqarosi(self, obj):
        return None

    def change_view(self, request, object_id, form_url="", extra_context=None):
        if request.method == "GET":
            obj = self.get_object(request, object_id)
            if obj is not None:
                jurnal.yoz(request, "korish", obj, fuqaro=self.jurnal_fuqarosi(obj), nomi=f"Admin: {obj}")
        return super().change_view(request, object_id, form_url, extra_context)
