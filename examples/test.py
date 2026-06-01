import win32com.client
import os

acad = win32com.client.Dispatch("AutoCAD.Application")
acad.Visible = True

dwg_path = os.path.abspath(r"..\1.dwg\1.dwg")
doc = acad.Documents.Open(dwg_path)

print(f"已打开: {doc.Name}")
print(f"图元数量: {doc.ModelSpace.Count}")

for entity in doc.ModelSpace:
    print(f"  [{entity.ObjectName}] {entity.EntityName}")
