
from django.contrib import admin
from .models import ConstrainsFile, TB_Machine, TB_MachinePerformance,shoopfloor_calculation,CuringMachine,sku_info
from .models import TB_machine_with_sku,CuringMachine_Performance
admin.site.site_header = "Yokohama administrator"
admin.site.site_title = "Admin"
admin.site.index_title = "Yokohama Dashboard"
admin.site.register(ConstrainsFile)
admin.site.register(TB_Machine)
admin.site.register(TB_MachinePerformance)
admin.site.register(shoopfloor_calculation)
admin.site.register(CuringMachine)
admin.site.register(sku_info)
admin.site.register(TB_machine_with_sku)
admin.site.register(CuringMachine_Performance)