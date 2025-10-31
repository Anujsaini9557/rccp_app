import os
from mimetypes import inited
from pickle import APPEND

from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import render,redirect
from django.contrib.auth.decorators import login_required
from numpy.ma.core import append

from .models import ConstrainsFile,sku_info
from django.contrib import messages
from django.contrib.auth import authenticate, login as auth_login
import pandas as pd
from .models import sku_info, TB_machine_with_sku,TB_MachinePerformance,shoopfloor_calculation

@login_required
def home(request):
    return render(request, 'home.html')


def login(request):
    if request.method == 'GET':
        return render(request, 'login.html')
    error = None
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')

        user = authenticate(request, username=username, password=password)

        if user is not None:
            auth_login(request, user)
            return render(request, 'home.html')
        else:
            error = "Invalid username or password"

    return render(request, 'login.html', {'error': error})

def new_mps(request):
    # Get existing MPS file object if it exists
    try:
        existing_mps = ConstrainsFile.objects.get(filename='MPS')
        current_file_name = existing_mps.excel_sheet.name.split('/')[-1]  # just filename, not full path
    except ConstrainsFile.DoesNotExist:
        existing_mps = None
        current_file_name = None

    if request.method == 'GET':
        return render(request, 'new_mps.html', {'current_file_name': current_file_name})

    if request.method == 'POST':
        uploaded_file = request.FILES.get('excel_sheet')

        if not uploaded_file:
            messages.error(request, "Please upload a file.")
            return render(request, 'new_mps.html', {'current_file_name': current_file_name})

        if not uploaded_file.name.endswith(('.xls', '.xlsx')):
            messages.error(request, "Please upload an Excel file (.xls or .xlsx).")
            return render(request, 'new_mps.html', {'current_file_name': current_file_name})

        try:
            obj = ConstrainsFile.objects.get(filename='MPS')
            obj.excel_sheet = uploaded_file
            obj.save()
            messages.success(request, "MPS file updated successfully!")
        except ConstrainsFile.DoesNotExist:
            ConstrainsFile.objects.create(filename='MPS', excel_sheet=uploaded_file)
            messages.success(request, "MPS file uploaded successfully!")

        # Update current_file_name after upload
        current_file_name = uploaded_file.name

        return render(request, 'new_mps.html', {'current_file_name': current_file_name})



def mps_validate(request):
    from django.shortcuts import render
    from .models import sku_info
    import os, pandas as pd

    # Get existing MPS file
    existing_mps = ConstrainsFile.objects.get(filename='MPS')
    relative_path = existing_mps.excel_sheet.name
    full_path = os.path.join(settings.MEDIA_ROOT, relative_path)

    pd.set_option('future.no_silent_downcasting', True)

    # Read Excel file
    df = pd.read_excel(full_path)
    df = df.dropna(how='all')
    df.reset_index(drop=True, inplace=True)

    # Adjust headers if not set properly
    if 'SKU Code' not in df.columns:
        df.columns = df.iloc[0]
        df = df[1:]
        df.reset_index(drop=True, inplace=True)

    df = df.fillna("").infer_objects(copy=False)

    # ✅ Get all valid SKU codes from DB — ensure all are uppercase and stripped
    valid_sku_codes = set(code.strip().upper() for code in sku_info.objects.values_list('sku_code', flat=True))
    data = []
    for _, row in df.iterrows():
        # Clean and normalize values
        code = str(row.get("SKU Code", "")).strip().upper()
        size = str(row.get("SKU Size", "")).strip()
        inch = str(row.get("Inch", "")).strip()
        qty = str(row.get("QTY", "")).strip()
        priority = str(row.get("Priority", "")).strip()

        invalid = False
        reasons = []

        # ✅ Validation checks
        if not code:
            invalid = True
            reasons.append("Missing SKU Code")
        elif code not in valid_sku_codes:
            invalid = True
            reasons.append(f"SKU Code '{code}' not found in DB")

        if not qty.isdigit():
            invalid = True
            reasons.append("Invalid QTY")

        data.append({
            'sku_code': code,
            'sku_size': size,
            'Inch': inch,
            'sku_qty': qty,
            'sku_priority': priority,
            'invalid': invalid,
            'reason': ", ".join(reasons)
        })

    return render(request, 'sku_show.html', {'data': data})






def get_rccp_plan(request):
    A01 = []; A02 = []; A03 = []; A04 = []; A05 = []
    B01 = []; B02 = []; B03 = []; B04 = []; B05 = []
    C01 = []; C02 = []; C03 = []; C04 = []

    # Step 2: Dictionary mapping machine names to lists
    machine_dict = {
        "A01": A01, "A02": A02, "A03": A03, "A04": A04, "A05": A05,
        "B01": B01, "B02": B02, "B03": B03, "B04": B04, "B05": B05,
        "C01": C01, "C02": C02, "C03": C03, "C04": C04
    }

    # Step 3: Add machine performance
    for machine_code, machine_list in machine_dict.items():
        try:
            result = tb_machine_performance(machine_code, 'january', 2025)
            machine_list.append(result)
            cur = CuringMachine_performance(machine_code, 'january', 2025)

        except Exception as e:
            return HttpResponse(f"Error processing {machine_code}: {e}")

    if request.method == "POST":
        sku_list = []
        index = 0

        while True:
            sku_code = request.POST.get(f"data-{index}-sku_code")
            if not sku_code:
                break
            sku_size = request.POST.get(f"data-{index}-sku_size")
            sku_qty = request.POST.get(f"data-{index}-sku_qty")
            sku_priority = request.POST.get(f"data-{index}-sku_priority")

            try:
                sku_obj = sku_info.objects.get(sku_code=sku_code)
                sku_inch = sku_obj.sku_inch
                sku_type = sku_obj.sku_type
            except sku_info.DoesNotExist:
                sku_inch = None
                sku_type = None

            total_machines = 0
            if sku_inch and sku_type:
                machines = TB_machine_with_sku.objects.filter(
                    machine_size=sku_inch,
                    machine_type=sku_type
                )

                total_machines = sum(m.machine_no.count() for m in machines)
                s_machine = []
                if total_machines == 1 :
                    for m in machines:
                        s_machine.append(m)
                        machine_numbers = [x.machine_no for x in m.machine_no.all()]
                        for i in machine_numbers:
                            performance_value = [sku_code, round(float(sku_qty) * 15 / 60),sku_size]
                            if i in machine_dict:
                                sku_qty = float(sku_qty)
                                available = machine_dict[i][0]
                                if len(machine_dict[i]) == 1:
                                    machine_dict[i].append(sku_inch)

                                if available >= (sku_qty * 15) and available != 0:
                                    machine_dict[i].append(performance_value)
                                    machine_dict[i][0] = available - (sku_qty * 15)
                                    machine_dict[i][1] = sku_inch
                                    sku_qty = 0
                                elif available < (sku_qty * 15) and available != 0:
                                    a = (sku_qty * 15) - available
                                    machine_dict[i].append([sku_code, round(available / 60, 2),sku_size])
                                    machine_dict[i][0] = 0
                                    machine_dict[i][1] = sku_inch
                                    sku_qty = a // 15

            sku_list.append({
                "sku_code": sku_code,
                "sku_inch": sku_inch,
                "sku_type": sku_type,
                "sku_qty": sku_qty,
                "sku_priority": sku_priority,
                "total_machines": total_machines
            })
            index += 1
        # try:
        #     sku_list = sorted(sku_list, key=lambda x: int(x["sku_priority"]) if x["sku_priority"] else 9999)
        # except Exception as e:
        #     return HttpResponse(f"Error processing in sorting sku -- {sku_code}: {e}")
        updated_qty = {}
        for i in sku_list:
            try:
                sku_obj = sku_info.objects.get(sku_code=i["sku_code"])
                sku_code = i["sku_code"]
                sku_qty = i["sku_qty"]
                sku_inch = sku_obj.sku_inch
                sku_type = sku_obj.sku_type
            except sku_info.DoesNotExist:
                sku_inch = None
                sku_type = None
            if sku_inch and sku_type:
                machines = TB_machine_with_sku.objects.filter(
                    machine_size=sku_inch,
                    machine_type=sku_type
                )
                all_machine_numbers = []

                for m in machines:
                    machine_numbers = m.machine_no.values_list('machine_no', flat=True)
                    all_machine_numbers.extend(machine_numbers)
                    machine_selection = []
                    for j in machine_numbers:
                        machine_selection.append([j,machine_dict[j][0]])
                    M = close_machine_selection(machine_selection, sku_qty)
                    # closest_machine = min(machine_selection, key=lambda x: abs(x[1] - float(sku_qty) * 15))
                    #
                    # M, value = closest_machine
                    # machine_selection.remove(closest_machine)
                #----------------------------------------------------------------------------------

                    machine_dict, sku_qty, M = machine_update(machine_dict, M, sku_code, sku_qty, sku_inch, machine_selection,sku_size)
                    updated_qty[sku_code] = int(sku_qty)
                    # performance_value = [sku_code, round(float(sku_qty) * 15 / 60)]
                    #
                    # sku_qty = float(sku_qty)
                    # available = machine_dict[M][0]
                    # if len(machine_dict[M]) == 1:
                    #     machine_dict[M].append(sku_inch)
                    # if available >= (sku_qty * 15) and available != 0:
                    #     machine_dict[M].append(performance_value)
                    #     machine_dict[M][0] = available - (sku_qty * 15)
                    #     machine_dict[M][1] = sku_qty
                    #     sku_qty = 0
                    # elif available < (sku_qty * 15) and available != 0:
                    #     a = (sku_qty * 15) - available
                    #     machine_dict[M].append([sku_code, round(available / 60, 2)])
                    #     machine_dict[M][0] = 0
                    #     machine_dict[M][1] = sku_qty
                    #     sku_qty = a // 15
                    #     M = close_machine_selection(machine_selection, sku_qty)

                    #-------------------------------------------------------------------------



        for sku in sku_list:
            code = sku['sku_code']
            if code in updated_qty:
                sku['sku_qty'] = updated_qty[code]
        machine_data = []
        for machine, values in machine_dict.items():
            total_hour = 0
            if values:
                val = values[0]
                if isinstance(val, (int, float)):
                    total_hour = val
                elif isinstance(val, dict) and "performance" in val:
                    total_hour = val["performance"]

            # prepare SKU info (excluding first element)
            sku_info_list = values[2:] if len(values) > 2 else []
            # day_info = []
            # day = 0
            # hr = 0
            # for sku_code, hours in sku_info_list:
            #     while True:
            #         hours = hours - 22
            #         if hr > 0:
            #             hours = hours + hr
            #             day_info.append([sku_code, (22 - hr),day])
            #             hr = 0
            #             print([sku_code, (22 - hr),day])
            #         elif hours >= 0:
            #             day = day + 1
            #             day_info.append([sku_code, 22,day])
            #
            #         else:
            #             day = day + 1
            #             day_info.append([sku_code,( hours + 22 ), day])
            #             hr = hours
            #             break
            day_info = []
            day = 1
            remaining_hours = 0  # leftover hours in the current day

            for sku_code, hours,sku_size in sku_info_list:
                total_hours = hours

                while total_hours > 0:
                    available = 22 - remaining_hours  # how many hours are left in this day

                    if total_hours >= available:
                        # SKU fills the rest of this day completely
                        day_info.append([sku_code, available, day,sku_size,(available * 60 / 15)])
                        total_hours -= available
                        day += 1
                        remaining_hours = 0  # new day starts fresh
                    else:
                        # SKU only needs part of this day
                        day_info.append([sku_code, total_hours, day,sku_size,(available * 60 / 15)])
                        remaining_hours += total_hours  # occupy part of the day
                        total_hours = 0
            total_hourss = round((tb_machine_performance(machine,'january',2025) / 60),2)
            used_hour = total_hourss - round( total_hour / 60 ,2)
            machine_data.append({
                "machine": machine,
                "rest_hour": round( total_hour / 60 ,2),
                # "day_info":day_info,
                "sku_info": sku_info_list,
                "total_hour": total_hourss,
                "used_hour": used_hour,
            })
        # all_days = sorted({sku[2] for m in machine_data for sku in m['day_info']})
        return render(request, "rccp_plan.html", {
            "machine_data": machine_data,
            "sku_list": sku_list,
             # 'all_days': all_days
        })

    return render(request, "rccp_plan.html")











def tb_machine_performance(machine_no,month,year):
    perf = TB_MachinePerformance.objects.get(machine_no=machine_no)
    try:
        record = shoopfloor_calculation.objects.get(year=year)
        month = month.lower()
        if hasattr(record, month):
            value = getattr(record, month)
        else:
            return HttpResponse ("Invalid month: {month}")
    except shoopfloor_calculation.DoesNotExist:
        return  HttpResponse(f"No data found for year {year}")

    performance = (
            perf.working_no_of_shift *
            float(perf.hours_per_shift) *
            (float(perf.utilization) / 100) *
            (float(perf.efficiency) / 100) * 60 * value
    )
    return performance


def CuringMachine_performance(machine_no,month,year):
    perf = TB_MachinePerformance.objects.get(machine_no=machine_no)
    try:
        record = shoopfloor_calculation.objects.get(year=year)
        month = month.lower()
        if hasattr(record, month):
            value = getattr(record, month)
        else:
            return HttpResponse ("Invalid month: {month}")
    except shoopfloor_calculation.DoesNotExist:
        return  HttpResponse(f"No data found for year {year}")

    performance = (
            perf.working_no_of_shift *
            float(perf.hours_per_shift) *
            (float(perf.utilization) / 100) *
            (float(perf.efficiency) / 100) * 60 * value
    )
    return performance

def close_machine_selection(machine_selection, sku_qty):
    if not machine_selection:
        return None, None

    closest_machine = min(machine_selection, key=lambda x: abs(x[1] - float(sku_qty) * 15))
    M, value = closest_machine

    # Remove that machine from the list
    machine_selection.remove(closest_machine)

    return M

# def machine_update(machine_dict, M, sku_code, sku_qty, sku_inch, machine_selection):
#     performance_value = [sku_code, round(float(sku_qty) * 15 / 60)]
#     sku_qty = float(sku_qty)
#     available = machine_dict[M][0]
#     if len(machine_dict[M]) == 1:
#         machine_dict[M].append(sku_inch)
#     if available >= (sku_qty * 15) and available != 0:
#         machine_dict[M].append(performance_value)
#         machine_dict[M][0] = available - (sku_qty * 15)
#         machine_dict[M][1] = sku_qty
#         sku_qty = 0
#     elif available < (sku_qty * 15) and available != 0:
#         a = (sku_qty * 15) - available
#         machine_dict[M].append([sku_code, round(available / 60, 2)])
#         machine_dict[M][0] = 0
#         machine_dict[M][1] = sku_qty
#         sku_qty = a // 15
#         M = close_machine_selection(machine_selection, sku_qty)
#         return machine_dict

def machine_update(machine_dict, M, sku_code, sku_qty, sku_inch, machine_selection,sku_size):
    if not M or M not in machine_dict:
        return machine_dict, sku_qty, None

    sku_qty = float(sku_qty)
    available = machine_dict[M][0] if machine_dict[M] else 0

    # Add SKU inch if not already present
    # if len(machine_dict[M]) == 1:
    #     machine_dict[M].append(sku_inch)
    #
    performance_value = [sku_code, round(sku_qty * 15 / 60, 2),sku_size]
    #
    # # Case 1: full allocation
    # if available >= (sku_qty * 15) and available != 0:
    #     machine_dict[M].append(performance_value)
    #     machine_dict[M][0] = available - (sku_qty * 15)
    #     machine_dict[M][1] = sku_qty
    #     sku_qty = 0
    #
    # # Case 2: partial allocation
    # elif available < (sku_qty * 15) and available != 0:
    #     remaining = (sku_qty * 15) - available
    #     machine_dict[M].append([sku_code, round(available / 60, 2)])
    #     machine_dict[M][0] = 0
    #     machine_dict[M][1] = sku_qty
    #     sku_qty = remaining / 15
    if len(machine_dict[M]) == 1:
        machine_dict[M].append(sku_inch)
    if available >= (sku_qty * 15) and available >500  and sku_qty > 10:
        if sku_inch != machine_dict[M][1]:
            available = available - 480
        machine_dict[M].append(performance_value)
        machine_dict[M][0] = available - (sku_qty * 15)
        machine_dict[M][1] = sku_inch
        sku_qty = 0
    elif available < (sku_qty * 15) and available > 500 and sku_qty > 10:
        if sku_inch != machine_dict[M][1]:
            available = available - 480
        a = (sku_qty * 15) - available
        machine_dict[M].append([sku_code, round(available / 60, 2),sku_size])
        machine_dict[M][0] = 0
        machine_dict[M][1] = sku_inch
        sku_qty = a // 15
        M = close_machine_selection(machine_selection, sku_qty)
        if M:
            machine_dict, sku_qty, M = machine_update(machine_dict, M, sku_code, sku_qty, sku_inch, machine_selection,sku_size)


    else:
        M = close_machine_selection(machine_selection, sku_qty)
        if M:
            machine_dict, sku_qty, M = machine_update(machine_dict, M, sku_code, sku_qty, sku_inch, machine_selection,sku_size)

    return machine_dict, sku_qty, M













