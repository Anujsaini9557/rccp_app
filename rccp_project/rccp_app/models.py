from django.db import models
from django.db.models.signals import post_delete, pre_save
from django.dispatch import receiver
from django.core.validators import MinValueValidator, MaxValueValidator
import os


class ConstrainsFile(models.Model):  # ✅ Class names should use PascalCase
    FILE_CHOICES = [
        ('TB_MACHINE', 'TB_MACHINE'),
        ('CURING_MACHINE', 'CURING_MACHINE'),
        ('SKU', 'SKU'),
        ('MPS', 'MPS')
    ]

    filename = models.CharField(max_length=30, choices=FILE_CHOICES, blank=False, null=False)
    excel_sheet = models.FileField(upload_to='excel_file/', blank=False, null=False)

    def __str__(self):
        return self.filename


# ✅ Signal to delete file from storage when model instance is deleted

@receiver(post_delete, sender=ConstrainsFile)
def delete_file_on_model_delete(sender, instance, **kwargs):
    if instance.excel_sheet:
        if instance.excel_sheet.storage.exists(instance.excel_sheet.name):
            instance.excel_sheet.delete(save=False)

@receiver(pre_save, sender=ConstrainsFile)
def delete_old_file_on_change(sender, instance, **kwargs):
    if not instance.pk:
        return

    try:
        old_file = ConstrainsFile.objects.get(pk=instance.pk).excel_sheet
    except ConstrainsFile.DoesNotExist:
        return

    if old_file.name != instance.excel_sheet.name:
        if old_file.storage.exists(old_file.name):
            old_file.delete(save=False)

class TB_Machine(models.Model):
    PHASE_CHOICES = [
        ('PH1', 'PH1'),
        ('PH2', 'PH2'),
        ('PH3', 'PH3'),
    ]
    TYPE = [
        ('YRC', 'YRC'),
        ('VMI', 'VMI'),
    ]

    machine_no = models.CharField(max_length=10, unique=True,primary_key=True)
    machine = models.CharField(max_length=30)
    machine_type = models.CharField(max_length=10,choices=TYPE,blank=False, null=False)
    machine_desc = models.CharField(max_length=100,blank=True, null=True)
    phase = models.CharField(max_length=10,choices=PHASE_CHOICES, blank=False, null=False)
    remark = models.CharField(max_length=100,blank=True, null=True)

    def __str__(self):
        return self.machine_no

class TB_MachinePerformance(models.Model):
    machine_no = models.OneToOneField(TB_Machine,on_delete=models.CASCADE,primary_key=True) # Or use ForeignKey if linked to another model
    working_no_of_shift = models.PositiveIntegerField()
    hours_per_shift = models.DecimalField(max_digits=5, decimal_places=1)
    utilization = models.DecimalField(max_digits=5, decimal_places=1)  # e.g., 85.50 for 85.5%
    efficiency = models.DecimalField(max_digits=5, decimal_places=1)   # e.g., 92.00 for 92%
    remark = models.CharField(max_length=100,blank=True, null=True)

    def __str__(self):
        return str(self.machine_no)

class shoopfloor_calculation(models.Model):
    year = models.PositiveIntegerField(primary_key=True,blank=False, null=False)
    january = models.PositiveIntegerField(blank=False, null=False)
    february = models.PositiveIntegerField(blank=False, null=False)
    march = models.PositiveIntegerField(blank=False, null=False)
    april = models.PositiveIntegerField(blank=False, null=False)
    may = models.PositiveIntegerField(blank=False, null=False)
    june = models.PositiveIntegerField(blank=False, null=False)
    july = models.PositiveIntegerField(blank=False, null=False)
    august = models.PositiveIntegerField(blank=False, null=False)
    september = models.PositiveIntegerField(blank=False, null=False)
    october = models.PositiveIntegerField(blank=False, null=False)
    november = models.PositiveIntegerField(blank=False, null=False)
    december = models.PositiveIntegerField(blank=False, null=False)

    def __str__(self):
        return str(self.year)



class CuringMachine(models.Model):
    MACHINE_TYPE_CHOICES = [
        ('YRC', 'YRC'),
        ('VMI', 'VMI'),
    ]

    PHASE_CHOICES = [
        ('PH1', 'PH1'),
        ('PH2', 'PH2'),
        ('PH3', 'PH3'),
    ]
    NO_OF_CAVITY = [
        ('1', '1'),
        ('2', '2'),
    ]
    machine_no = models.CharField(max_length=20, primary_key=True)  # Primary Key
    machine = models.CharField(max_length=50)
    machine_type = models.CharField(max_length=10, choices=MACHINE_TYPE_CHOICES)
    machine_desc = models.CharField(max_length=100,blank=True, null=True)
    phase = models.CharField(max_length=5, choices=PHASE_CHOICES)
    no_of_cavity = models.CharField(max_length=2, choices=NO_OF_CAVITY)
    remark = models.CharField(max_length=100,blank=True, null=True)

    def __str__(self):
        return self.machine_no

class sku_info(models.Model):
    sku_code = models.CharField(max_length=10, primary_key=True)
    sku_size = models.CharField(max_length=20)
    sku_inch = models.IntegerField(
        validators=[MinValueValidator(12), MaxValueValidator(20)],
        help_text="Enter a value between 12 and 20"
    )
    sku_type = models.CharField(max_length=10)
    sku_desc = models.CharField(max_length=100,blank=True, null=True)
    remarks = models.CharField(max_length=100,blank=True, null=True)
    def __str__(self):
        return f"{ self.sku_code } | {self.sku_size}"

class TB_machine_with_sku(models.Model):
    machine_type = models.CharField(max_length=10)
    machine_size = models.CharField(max_length=20)
    machine_no = models.ManyToManyField(TB_Machine)
    description = models.CharField(max_length=100,blank=True, null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=[ 'machine_size', 'machine_type'], name='unique_machine_combination')
        ]

    def __str__(self):
        return f"{self.machine_size} | {self.machine_type}"


class CuringMachine_Performance(models.Model):
    machine_no = models.OneToOneField(CuringMachine,on_delete=models.CASCADE,primary_key=True) # Or use ForeignKey if linked to another model
    working_no_of_shift = models.PositiveIntegerField()
    hours_per_shift = models.DecimalField(max_digits=5, decimal_places=1)
    utilization = models.DecimalField(max_digits=5, decimal_places=1)  # e.g., 85.50 for 85.5%
    efficiency = models.DecimalField(max_digits=5, decimal_places=1)   # e.g., 92.00 for 92%
    remark = models.CharField(max_length=100,blank=True, null=True)

    def __str__(self):
        return str(self.machine_no)




