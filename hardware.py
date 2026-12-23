"""Inventário detalhado somente leitura. Sem drivers ou dependências adicionais."""
import os
import csv
import ctypes as C
import uuid
from pathlib import Path
from sistema import SYS, read_json, run, psutil
from desempenho import Tarefa
from idioma import tr
from visual import texto
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QTabWidget,
    QScrollArea, QWidget, QFrame, QPushButton, QApplication, QFileDialog, QMessageBox, QTabBar, QListWidget, QStackedWidget)

# Campos consultados explicitamente, sem números de série ou outros identificadores privados.
GRUPOS = {
    "Sistema": ("Win32_OperatingSystem", {
        "Caption": ("Edição",""), "OSArchitecture": ("Arquitetura",""), "Version": ("Versão",""), "BuildNumber": ("Compilação","")}),
    "Computador": ("Win32_ComputerSystem", {"Manufacturer": ("Fabricante",""), "Model": ("Modelo",""), "SystemType": ("Arquitetura",""), "Name": ("Nome do computador",""), "Domain": ("Domínio",""), "TotalPhysicalMemory": ("Memória física","GiB"), "NumberOfLogicalProcessors": ("Processadores lógicos","")}),
    "Processador": ("Win32_Processor", {
        "Name": ("Modelo", ""), "Manufacturer": ("Fabricante", ""),
        "SocketDesignation": ("Soquete", ""), "NumberOfCores": ("Núcleos", ""),
        "NumberOfLogicalProcessors": ("Processadores lógicos", ""),
        "MaxClockSpeed": ("Frequência máxima informada", " MHz"),
        "L2CacheSize": ("Cache L2", " KiB"), "L3CacheSize": ("Cache L3", " KiB"),
        "VirtualizationFirmwareEnabled": ("Virtualização habilitada", "")}),
    "Placa de vídeo": ("Win32_VideoController", {
        "Name": ("Modelo", ""), "VideoProcessor": ("Processador gráfico", ""),
        "AdapterCompatibility": ("Fabricante", ""), "DriverVersion": ("Versão do driver", ""),
        "CurrentHorizontalResolution": ("Resolução horizontal", " px"),
        "CurrentVerticalResolution": ("Resolução vertical", " px"),
        "CurrentRefreshRate": ("Taxa de atualização", " Hz"),
        "Status": ("Estado informado", "")}),
    "Memória RAM": ("Win32_PhysicalMemory", {
        "DeviceLocator": ("Slot", ""), "BankLabel": ("Banco", ""),
        "Manufacturer": ("Fabricante", ""), "PartNumber": ("Modelo", ""),
        "Capacity": ("Capacidade", "GiB"), "SMBIOSMemoryType": ("Tipo", "tipo"),
        "Speed": ("Velocidade nominal", " MT/s"), "ConfiguredClockSpeed": ("Velocidade configurada", " MT/s"),
        "FormFactor": ("Formato", "formato")}),
    "Placa-mãe": ("Win32_BaseBoard", {
        "Manufacturer": ("Fabricante", ""), "Product": ("Modelo", ""), "Version": ("Revisão", "")}),
    "Discos": ("Win32_DiskDrive", {
        "Model": ("Modelo", ""), "Size": ("Capacidade", "GiB"), "InterfaceType": ("Interface informada pelo Windows", ""),
        "FirmwareRevision": ("Firmware", ""), "MediaType": ("Tipo informado pelo Windows", ""),
        "Status": ("Estado informado", "")}),
    "BIOS": ("Win32_BIOS", {"Manufacturer": ("Fabricante", ""), "SMBIOSBIOSVersion": ("Versão", "")}),
    "Rede": ("Win32_NetworkAdapter", {"Name": ("Modelo",""), "NetConnectionID": ("Conexão",""), "NetEnabled": ("Ativo",""), "Speed": ("Velocidade informada"," bit/s")}),
}

def formatar(value, unit):
    if value is None or value == "" or (unit and isinstance(value, (int,float)) and value <= 0):
        return "Não disponível"
    if isinstance(value, bool):
        return "Sim" if value else "Não"
    if unit == "GiB":
        return f"{float(value)/2**30:.2f} GiB"
    if unit == "tipo":
        return {20:"DDR",21:"DDR2",24:"DDR3",26:"DDR4",27:"LPDDR",28:"LPDDR2",29:"LPDDR3",30:"LPDDR4",34:"DDR5",35:"LPDDR5"}.get(value,"Não identificado")
    if unit == "formato":
        return {8:"DIMM",12:"SO-DIMM"}.get(value,"Não identificado")
    return str(value).strip() + unit

def nvidia_exe():
    paths = [SYS / "nvidia-smi.exe"]
    if os.getenv("ProgramFiles"):
        paths.append(Path(os.environ["ProgramFiles"]) / "NVIDIA Corporation/NVSMI/nvidia-smi.exe")
    return next((p for p in paths if p.is_file()), None)

def nvidia(fields):
    exe = nvidia_exe()
    if not exe: return []
    try:
        raw = run([exe, "--query-gpu="+",".join(fields), "--format=csv,noheader,nounits"], timeout=6)
        return [[v.strip() for v in row] for row in csv.reader(raw.splitlines()) if len(row)==len(fields)]
    except Exception:
        return []

def adaptadores_dxgi():
    """Memória gráfica em SIZE_T (64 bits). API nativa, sem drivers extras."""
    if os.name != "nt": return []
    class Desc(C.Structure):
        _fields_ = [("Description", C.c_wchar*128),
                    ("VendorId", C.c_uint32), ("DeviceId", C.c_uint32),
                    ("SubSysId", C.c_uint32), ("Revision", C.c_uint32),
                    ("DedicatedVideoMemory", C.c_size_t), ("DedicatedSystemMemory", C.c_size_t),
                    ("SharedSystemMemory", C.c_size_t), ("LuidLow", C.c_uint32),
                    ("LuidHigh", C.c_int32), ("Flags", C.c_uint32)]
    def method(ptr, index, restype, *args):
        vtable = C.cast(ptr, C.POINTER(C.POINTER(C.c_void_p))).contents
        return C.WINFUNCTYPE(restype, C.c_void_p, *args)(vtable[index])
    factory=C.c_void_p()
    rows=[]
    try:
        dll=C.WinDLL(str(SYS/"dxgi.dll"))
        create=dll.CreateDXGIFactory1
        create.argtypes=[C.c_void_p,C.POINTER(C.c_void_p)]; create.restype=C.c_long
        iid=(C.c_ubyte*16).from_buffer_copy(uuid.UUID("770aae78-f26f-4dba-a829-253c83d1b387").bytes_le)
        if create(iid,C.byref(factory))!=0 or not factory: return []
        for index in range(64):
            adapter=C.c_void_p()
            if method(factory,12,C.c_long,C.c_uint32,C.POINTER(C.c_void_p))(factory,index,C.byref(adapter))!=0 or not adapter: break
            try:
                d=Desc()
                if method(adapter,10,C.c_long,C.POINTER(Desc))(adapter,C.byref(d))!=0 or d.Flags & 2: continue
                rows.append({"Modelo":d.Description, "Fonte":"Windows DXGI",
                    "Memória de vídeo dedicada":f"{d.DedicatedVideoMemory/2**30:.2f} GiB",
                    "Memória de sistema compartilhável":f"{d.SharedSystemMemory/2**30:.2f} GiB",
                    "ID fabricante / dispositivo":f"{d.VendorId:04X} / {d.DeviceId:04X}"})
            finally:
                method(adapter,2,C.c_uint32)(adapter)
    except (OSError, AttributeError, ValueError):
        return rows
    finally:
        if factory: method(factory,2,C.c_uint32)(factory)
    return rows

def consultar():
    script = ["$r=[ordered]@{}"]
    for key,(cls, fields) in GRUPOS.items():
        script.append(f"try {{ $r['{key}']=@(Get-CimInstance {cls} | Select-Object {','.join(fields)}) }} catch {{ $r['{key}']=@() }}")
    script.append("ConvertTo-Json -InputObject $r -Depth 4 -Compress")
    raw = read_json(";".join(script))
    result = {}
    for key,(_,fields) in GRUPOS.items():
        rows = raw.get(key) or []
        result[key] = [{label:formatar(row.get(field),unit) for field,(label,unit) in fields.items()} for row in rows]
    # AdapterRAM WMI é uint32 e pode truncar VRAM superior a 4 GiB.
    # Exibe somente a memória dedicada medida pelo driver NVIDIA quando disponível.
    adapters = adaptadores_dxgi()
    result["Placa de vídeo"].extend(adapters)
    for name, mem, driver in ([] if adapters else nvidia(["name","memory.total","driver_version"])):
        result["Placa de vídeo"].append({"Modelo":name,"Fonte":"NVIDIA (nvidia-smi)",
            "Memória dedicada":mem+" MiB" if mem.isdigit() else "Não disponível","Driver":driver})
    return result

def gpu_live():
    rows = nvidia(["name","utilization.gpu","temperature.gpu","memory.used"])
    if rows:return "\n".join(f"{name}: utilização {u+'%' if u.isdigit() else 'N/D'} • temperatura {t+' °C' if t.isdigit() else 'N/D'} • VRAM {m+' MiB' if m.isdigit() else 'N/D'}" for name,u,t,m in rows)
    from sistema import gpu
    d=gpu()
    return f"{d.get('nome') or 'GPU'} • Uso: {str(d['uso'])+'%' if d.get('uso') is not None else 'N/D'} • Temperatura: {str(d['temp'])+' °C' if d.get('temp') is not None else 'N/D'}"

class TelaHardware(QDialog):
    def __init__(self, parent, initial):
        super().__init__(parent)
        self.setWindowTitle(tr("Detalhes de hardware"))
        self.resize(960, 540)
        self.job = None; self.sensor_job = None; self.data = {}; self.closing = False
        self.tabs = QStackedWidget(); self.menu=QListWidget(); self.menu.setMaximumWidth(185); self.layouts = {}; self.live = {}
        layout = QVBoxLayout(self)
        layout.addWidget(texto("Informações de hardware", "heading"))
        self.status = texto("Consultando componentes do Windows…", "sub")
        layout.addWidget(self.status); body_layout=QHBoxLayout(); layout.addLayout(body_layout,1); body_layout.addWidget(self.menu); body_layout.addWidget(self.tabs,1)
        for key in GRUPOS:
            page = QWidget(); outer = QVBoxLayout(page)
            live = texto("", "sub"); live.hide(); outer.addWidget(live); self.live[key]=live
            scroll = QScrollArea(); scroll.setWidgetResizable(True); outer.addWidget(scroll)
            body = QWidget(); rows = QVBoxLayout(body)
            rows.addWidget(texto("Consultando…", "sub"))
            rows.addStretch(); scroll.setWidget(body); self.layouts[key]=rows
            self.menu.addItem(tr(key)); self.tabs.addWidget(page)
        self.menu.currentRowChanged.connect(self.tabs.setCurrentIndex)
        self.menu.setCurrentRow(list(GRUPOS).index(initial) if initial in GRUPOS else 0)
        buttons = QHBoxLayout()
        self.copy = QPushButton(tr("Copiar seção")); self.copy.clicked.connect(lambda:QApplication.clipboard().setText(self.report(list(GRUPOS)[self.tabs.currentIndex()])))
        self.copy_all=QPushButton(tr("Copiar tudo")); self.copy_all.clicked.connect(lambda:QApplication.clipboard().setText(self.report()))
        self.export = QPushButton(tr("Exportar TXT")); self.export.clicked.connect(self.salvar)
        self.copy.setEnabled(False); self.copy_all.setEnabled(False); self.export.setEnabled(False)
        buttons.addWidget(self.copy); buttons.addWidget(self.copy_all); buttons.addWidget(self.export);
        native=QPushButton("Informações do Windows");native.clicked.connect(self.abrir_nativo);buttons.addWidget(native);buttons.addStretch()
        self.close_button=QPushButton(tr("Fechar")); self.close_button.clicked.connect(self.reject); buttons.addWidget(self.close_button)
        layout.addLayout(buttons)
        self.timer=QTimer(self); self.timer.setInterval(2500); self.timer.timeout.connect(self.update_live)
        self.tabs.currentChanged.connect(self.update_live)
        self.job=Tarefa(consultar,self); self.job.resultado.connect(self.render); self.job.finished.connect(self.ready); self.job.start()

    def abrir_nativo(self):
        """Mantém o acesso secundário ao relatório oficial."""
        from sistema import launch
        try:launch("msinfo32.exe")
        except Exception as e:self.status.setText(str(e))

    def ready(self):
        self.job.deleteLater(); self.job=None
        if self.closing: self.reject()
        else: self.timer.start(); self.update_live()

    def render(self, result):
        if isinstance(result,Exception):
            self.status.setText("Consulta incompleta: "+str(result)[:250]); result={}
        else:
            self.status.setText("Dados informados pelo Windows e pelos drivers disponíveis.")
        self.data=result
        for key,layout in self.layouts.items():
            while layout.count():
                element=layout.takeAt(0)
                if element.widget(): element.widget().deleteLater()
            rows=result.get(key,[])
            if not rows: layout.addWidget(texto("Informações não disponíveis neste computador.", "sub"))
            for i, row in enumerate(rows,1):
                frame=QFrame(); frame.setObjectName("card"); card=QVBoxLayout(frame)
                card.addWidget(texto(row.get("Modelo") or f"{key} {i}", "section"))
                for pos,(field,value) in enumerate(row.items()):
                    stripe=QFrame(); stripe.setObjectName("stripe" if pos%2==0 else "")
                    line=QHBoxLayout(stripe); line.setContentsMargins(8,4,8,4); line.addWidget(texto(field,"sub"),1)
                    v=texto(value); v.setTextInteractionFlags(Qt.TextSelectableByMouse); line.addWidget(v,2)
                    card.addWidget(stripe)
                layout.addWidget(frame)
            layout.addStretch()
        self.copy.setEnabled(bool(result)); self.copy_all.setEnabled(bool(result)); self.export.setEnabled(bool(result))

    def update_live(self, *_):
        if self.job or self.closing or not self.isVisible(): return
        key=list(GRUPOS)[self.tabs.currentIndex()]
        if key=="Processador":
            f=psutil.cpu_freq()
            self.live[key].setText(f"Uso: {psutil.cpu_percent():.0f}%   •   Frequência informada: {f.current:.0f} MHz" if f else f"Uso: {psutil.cpu_percent():.0f}%")
        elif key=="Memória RAM":
            m=psutil.virtual_memory(); self.live[key].setText(f"Em uso: {m.percent:.0f}%   •   Disponível: {m.available/2**30:.2f} GiB")
        elif key=="Placa de vídeo" and not self.sensor_job:
            self.sensor_job=Tarefa(gpu_live,self); self.sensor_job.resultado.connect(self.got_gpu)
            self.sensor_job.finished.connect(self.sensor_ready); self.sensor_job.start()
        if key in ("Processador","Memória RAM","Placa de vídeo"): self.live[key].show()

    def got_gpu(self, result):
        self.live["Placa de vídeo"].setText(result if isinstance(result,str) else "Sensores indisponíveis.")

    def sensor_ready(self):
        self.sensor_job.deleteLater(); self.sensor_job=None
        if self.closing: self.reject()

    def report(self,section=None):
        return "\n\n".join(key+"\n"+"\n\n".join("\n".join(f"{k}: {v}" for k,v in row.items()) for row in rows) for key,rows in self.data.items() if section is None or key==section)

    def salvar(self):
        p,_=QFileDialog.getSaveFileName(self,"Salvar relatório","Hardware.txt","Texto (*.txt)")
        if p:
            try: Path(p).write_text(self.report(),encoding="utf-8-sig")
            except OSError as exc: QMessageBox.warning(self,"Erro",str(exc))

    def reject(self):
        if self.job or self.sensor_job:
            self.status.setText("Aguarde a consulta atual para fechar.")
            self.timer.stop()
            self.closing=True
            self.close_button.setEnabled(False)
        else:
            self.timer.stop(); super().reject()
