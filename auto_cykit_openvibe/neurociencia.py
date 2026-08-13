#     \\\     
#      (o>    
#   \\_//)    
#    \_/_)    
#     _|_    

import xml.etree.ElementTree as ET
import tkinter as tk
from tkinter import filedialog, messagebox
import subprocess
import time
import os
import threading
import sys
import io
from PIL import Image, ImageTk
from configparser import ConfigParser

# esto parece ser necesario para el cuadro de status y los logs 
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

cfg = ConfigParser()

#print(os.getcwd())

config_path = os.path.join(os.getcwd(), "AutomatizadorCyKITOpenVibeServer_Designer", "eeg.cfg")

cfg.read(config_path)

eeg_config = cfg["eeg"]

class App:
    def __init__(self, master):
        self.master = master
        master.title("Automatizador")
        self.master.resizable(True, True)

        # Variables para almacenar los procesos
        self.proc_acquisition = None
        self.proc_cykit = None
        self.proc_designer = None
        
        # Archivo de log
        self.log_file = r".\log.txt"
        
        # Rutas por defecto
        self.default_cykit_path = os.path.join(eeg_config["cykit_path"])
        self.default_cykit_command = "{} {} 6 openvibe+generic+nocounter+noheader+nobattery+ovdelay:100+float+ovsamples:004".format(eeg_config["host"], eeg_config["port"])
        self.default_acq_designer_path = eeg_config["openvibe_path"]
        
        self.master.grid_rowconfigure(14, weight=1) 
        self.master.grid_columnconfigure(1, weight=1) 
        
        # Configuración de la ruta y script para CyKit
        self.label_cykit = tk.Label(master, text="Ruta CyKit:")
        self.label_cykit.grid(row=0, column=0, sticky="e", padx=5, pady=5)
        self.entry_cykit = tk.Entry(master, width=50)
        self.entry_cykit.grid(row=0, column=1, padx=5, pady=5, sticky="nsew")
        self.entry_cykit.insert(0, self.default_cykit_path)

        self.label_cykit_command = tk.Label(master, text="Comando CyKit:")
        self.label_cykit_command.grid(row=1, column=0, sticky="e", padx=5, pady=5)
        self.entry_cykit_command = tk.Entry(master, width=50)
        self.entry_cykit_command.grid(row=1, column=1, padx=5, pady=5, sticky="nsew")
        self.entry_cykit_command.insert(0, self.default_cykit_command) 

        # Configuración de la ruta para OpenViBE Acquisition Server
        self.label_acq = tk.Label(master, text="Ruta Acquisition Server:")
        self.label_acq.grid(row=2, column=0, sticky="e", padx=5, pady=5)
        self.entry_acq = tk.Entry(master, width=50)
        self.entry_acq.grid(row=2, column=1, padx=5, pady=5, sticky="nsew")
        self.entry_acq.insert(0, self.default_acq_designer_path) 

        # Configuración de la ruta para OpenViBE Designer
        self.label_designer = tk.Label(master, text="Ruta Designer:")
        self.label_designer.grid(row=3, column=0, sticky="e", padx=5, pady=5)
        self.entry_designer = tk.Entry(master, width=50)
        self.entry_designer.grid(row=3, column=1, padx=5, pady=5, sticky="nsew")
        self.entry_designer.insert(0, self.default_acq_designer_path) 

        # Datos del sujeto
        self.label_nombre = tk.Label(master, text="Nombre:")
        self.label_nombre.grid(row=4, column=0, sticky="e", padx=5, pady=5)
        self.entry_nombre = tk.Entry(master, width=50)
        self.entry_nombre.grid(row=4, column=1, padx=5, pady=5, sticky="nsew")
        
        self.label_edad = tk.Label(master, text="Edad:")
        self.label_edad.grid(row=5, column=0, sticky="e", padx=5, pady=5)
        self.entry_edad = tk.Entry(master, width=50)
        self.entry_edad.grid(row=5, column=1, padx=5, pady=5, sticky="nsew")
        
        self.label_genero = tk.Label(master, text="Genero:")
        self.label_genero.grid(row=6, column=0, sticky="e", padx=5, pady=5)
        self.entry_genero = tk.Entry(master, width=50)
        self.entry_genero.grid(row=6, column=1, padx=5, pady=5, sticky="nsew")
        
        self.label_pat = tk.Label(master, text="Patologías:")
        self.label_pat.grid(row=7, column=0, sticky="e", padx=5, pady=5)
        self.entry_pat = tk.Entry(master, width=50)
        self.entry_pat.grid(row=7, column=1, padx=5, pady=5, sticky="nsew")
        
        self.label_et = tk.Label(master, text="Etiquetas:")
        self.label_et.grid(row=8, column=0, sticky="e", padx=5, pady=5)
        self.entry_et = tk.Entry(master, width=50)
        self.entry_et.grid(row=8, column=1, padx=5, pady=5, sticky="nsew")
        
        self.label_carac = tk.Label(master, text="Caracteristicas:") 
        self.label_carac.grid(row=9, column=0, sticky="e", padx=5, pady=5)
        self.entry_carac = tk.Entry(master, width=50)
        self.entry_carac.grid(row=9, column=1, padx=5, pady=5, sticky="nsew")
        
        # Botones para iniciar y detener los servicios
        self.btn_start_cykit = tk.Button(master, text="Iniciar aplicaciones", command=self.start_services)
        self.btn_start_cykit.grid(row=11, column=0, pady=10)
        self.grafica = tk.IntVar()
        self.check_button = tk.Checkbutton(root, text="Grafica", variable=self.grafica, onvalue=1, offvalue=0)
        self.check_button.grid(row=11, column=1, pady=10)
        self.btn_stop_cykit = tk.Button(master, text="Detener aplicaciones", command=self.stop_services)
        self.btn_stop_cykit.grid(row=11, column=2, pady=10)
        
        # Botones para controlar la grabación
        self.btn_record = tk.Button(master, text="Grabar", command=self.start_designer)
        self.btn_record.grid(row=12, column=0, pady=10)
        self.btn_pause = tk.Button(master, text="TimeStamp", command=self.time_stamp_record)
        self.btn_pause.grid(row=12, column=1, pady=10)
        self.btn_stop_recording = tk.Button(master, text="Detener Grabación", command=self.stop_recording)
        self.btn_stop_recording.grid(row=12, column=2, pady=10)
        self.btn_stop_recording.config(state=tk.DISABLED)
        self.btn_pause.config(state=tk.DISABLED)
        
        
        self.btn_selec_img = tk.Button(master, text="Seleccionar imagen", command=self.selec_img)
        self.btn_selec_img.grid(row=13, column=1, pady=10)

        # Cuadro de texto para mostrar el estado
        self.text_status = tk.Text(master, height=10, width=70)
        self.text_status.grid(row=14, column=0, columnspan=3, padx=5, pady=5, sticky="nsew")
        
        self.btn_clear_status = tk.Button(master, text="Limpiar Estado", command=self.clear_status)
        self.btn_clear_status.grid(row=15, column=1, pady=10)
        
        # Guardar la última vez que se pausó la grabación
        self.timestamp_time = time.time() 

    # tiempo para intentar asegurar que se inician los servicios correctamente
    def start_services(self):
        self.start_cykit()
        time.sleep(2)
        if self.proc_cykit:
            self.start_acquisition()

    def start_acquisition(self):
        acq_path = self.entry_acq.get()
        acq_path = os.path.join(acq_path, "openvibe-acquisition-server.exe")
        
        if not os.path.exists(acq_path):
            messagebox.showerror("Error", "Verifica que la ruta de OpenViBE Acquisition Server sea correcta.")
            return
        try:
            self.proc_acquisition = subprocess.Popen(
                acq_path,
                stdout=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace"
            )
            # hilo para recibir la salida del proceso
            threading.Thread(target=self.read_output, args=(self.proc_acquisition.stdout,)).start()
        except Exception as e:
            messagebox.showerror("Error", f"Error al iniciar OpenViBE Acquisition Server: {e}")

    def start_cykit(self):
        cykit_path = self.entry_cykit.get()
        cykit_command = self.entry_cykit_command.get()
        
        cykit_script = os.path.join(cykit_path, "CyKIT.py")
        
        if not os.path.exists(cykit_script):
            messagebox.showerror("Error", "No se encontró el archivo 'CyKIT.py' en la ruta especificada.")
            return

        try:
            comando = f'python -u {cykit_script} {cykit_command}'
            # esto es para que la salida del proceso se codifique en utf-8 y poder verla en el cuadro de estado
            env = os.environ.copy()
            env["PYTHONIOENCODING"] = "utf-8"
            self.proc_cykit = subprocess.Popen(
                comando,
                cwd=cykit_path,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",     
                errors="ignore",
                env=env
            )
            # hilo para recibir la salida del proceso
            threading.Thread(target=self.read_output, args=(self.proc_cykit.stdout,)).start()
        except Exception as e:
            messagebox.showerror("Error", f"Error al ejecutar CyKit: {e}")

            
    def configurar_escenario(self):
        ruta_escenario = filedialog.askopenfilename(title="Seleccionar Escenario XML")
        if not os.path.exists(ruta_escenario):
            messagebox.showerror("Error", "No se seleccionó un escenario.")
            return

        self.csv_path = filedialog.asksaveasfilename(title="Guardar CSV", defaultextension=".csv", initialfile= self.entry_nombre.get() + ".csv")
        if not self.csv_path:
            messagebox.showerror("Error", "No se seleccionó una ubicación valida para el archivo CSV.")
            return

        # esto es lo que modifica el escenario .xml
        try:
            tree = ET.parse(ruta_escenario)
            root = tree.getroot()
            for box in root.findall(".//Box"):
                nombre = box.find("Name")
                if nombre.text == "CSV File Writer":
                    settings = box.find("Settings")
                    for setting in settings.findall("Setting"):
                        if setting.find("Name").text == 'Filename':
                            setting.find("Value").text = self.csv_path
                if nombre.text == "Acquisition client":
                    settings = box.find("Settings")
                    for setting in settings.findall("Setting"):
                        if setting.find("Name").text == 'Acquisition server port':
                            setting.find("Value").text = self.entry_cykit_command.get().split()[1] 
            tree.write(ruta_escenario)
            messagebox.showinfo("Éxito", f"Escenario con salida CVS en: {self.csv_path}")
        except Exception as e:
            messagebox.showerror("Error", f"Error al configurar el escenario: {e}")
            
        return ruta_escenario

    def start_designer(self):
        nombre = self.entry_nombre.get().strip()
        if not nombre:
            messagebox.showerror("Error", "El campo 'Nombre' es obligatorio.")
            return
    
        try:
            edad = int(self.entry_edad.get().strip())
            if edad <= 0 or edad >= 130:
                raise ValueError
        except ValueError:
            messagebox.showerror("Error", "El campo 'Edad' debe ser un número entero mayor a 0 y menor a 130.")
            return

        designer_path = self.entry_designer.get()
        designer_path = os.path.join(designer_path, "openvibe-designer.exe")
        self.make_dir()
        self.make_txt()
        escenario_modificado = self.configurar_escenario()

        if not os.path.exists(designer_path) or not escenario_modificado:
            messagebox.showerror("Error", "Verifica las rutas seleccionadas.")
            return

        try:
            if self.grafica.get() == 1:
                comando = f'"{designer_path}" --no-gui --play "{escenario_modificado}"'
            else:
                comando = f'"{designer_path}" --invisible --play "{escenario_modificado}"'
            self.proc_designer = subprocess.Popen(comando)
            self.log_message("Grabación iniciada.")
            self.btn_stop_recording.config(state=tk.NORMAL)
            self.btn_pause.config(state=tk.NORMAL)
            self.timestamp_time = time.time()  # Reset the last pause time when starting the recording
        except Exception as e:
            messagebox.showerror("Error", f"Error al iniciar OpenViBE Designer: {e}")
    
    # esto es para leer la salida de los procesos y mostrarla en el cuadro de estado
    def read_output(self, pipe):
        for line in iter(pipe.readline, ''):
            if line:
                self.text_status.after(0, self.text_status.insert, tk.END, line)
                self.text_status.after(0, self.text_status.see, tk.END) 
                self.log_message(line.strip())
        pipe.close()

    def clear_status(self):
        self.text_status.delete('1.0', tk.END)
        #self.log_message("Se ha limpiado el cuadro de estado.")
        
    def log_message(self, message):
        self.text_status.insert(tk.END, message + "\n")
        with open(self.log_file, "a", encoding="utf-8") as log:
            if not message.isspace():
                log.write(time.strftime("%Y-%m-%d %H:%M:%S") + "\n")
                log.write(message + "\n")

    def time_stamp_record(self):
        try:
            timestamp = time.strftime("%Y-%m-%d_%H-%M-%S")
            csv_path = self.csv_path
            new_csv_path = csv_path.replace(".csv", f"_{timestamp}.csv")

            if not hasattr(self, "last_line_index"):
                self.last_line_index = 1

            with open(csv_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()

            new_block = lines[self.last_line_index:]
            if not new_block:
                messagebox.showinfo("Información", "No hay nuevas líneas para guardar en este bloque.")
                return

            with open(new_csv_path, 'w', encoding='utf-8') as new_file:
                new_file.write(lines[0])
                new_file.writelines(new_block)

            self.last_line_index = len(lines)
            self.log_message(f"Bloque guardado como: {new_csv_path}")
        except Exception as e:
            messagebox.showerror("Error", f"Error al guardar la grabación: {e}")

    def stop_recording(self):
        if self.proc_designer:
            try:
                self.btn_stop_recording.config(state=tk.DISABLED)
                self.btn_pause.config(state=tk.DISABLED)
                self.proc_designer.terminate()
                self.proc_designer.wait()
                self.proc_designer = None
                self.log_message("Grabación detenida.")
            except Exception as e:
                messagebox.showerror("Error", f"Error al detener la grabación: {e}")
        else:
            messagebox.showinfo("Información", "No hay grabación en curso para detener.")
            
    def stop_services(self):
        if self.proc_acquisition:
            try:
                self.proc_acquisition.terminate()
                self.proc_acquisition.wait()
                self.proc_acquisition = None
                self.log_message("OpenViBE Acquisition Server detenido.")
            except Exception as e:
                messagebox.showerror("Error", f"Error al detener OpenViBE Acquisition Server: {e}")
        if self.proc_cykit:
            try:
                self.proc_cykit.terminate()
                self.proc_cykit.wait()
                self.proc_cykit = None
                self.log_message("CyKit detenido.")
            except Exception as e:
                messagebox.showerror("Error", f"Error al detener CyKit: {e}")
        if self.proc_designer:
            try:
                self.proc_designer.terminate() 
                self.proc_designer.wait()
                self.proc_designer = None
                self.log_message("OpenViBE Designer detenido.")
            except Exception as e:
                messagebox.showerror("Error", f"Error al detener OpenViBE Designer): {e}")
    
    def make_txt(self):
        output_dir = os.path.join(os.getcwd(), self.entry_nombre.get())
        txt_path = os.path.join(output_dir, f"{self.entry_nombre.get()}.txt")
        if not os.path.exists(txt_path):
            with open(txt_path, 'w', encoding='utf-8') as file:
                file.write(self.entry_nombre.get() + "\n")
                file.write(self.entry_edad.get() + "\n")
                file.write(self.entry_genero.get() + "\n")
                file.write(self.entry_pat.get() + "\n")
                file.write(self.entry_et.get() + "\n")
                file.write(self.entry_carac.get())
                file.close()
                
    def make_dir (self):
        output_dir = os.path.join(os.getcwd(), self.entry_nombre.get())
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
    
    def selec_img(self):
        img_path = filedialog.askopenfilename(
            title="Seleccionar Imagen",
            filetypes=[("Image Files", "*.png;*.jpg;*.jpeg;*.bmp;*.gif")]
        )
        if not img_path:
            messagebox.showerror("Error", "No se seleccionó una imagen.")
            return

        try:
            img = Image.open(img_path)
            img_window = tk.Toplevel(self.master)
            img_window.title("Imagen Seleccionada")
            img_window.geometry("500x500") 
            img_window.resizable(True, True)  

            canvas = tk.Canvas(img_window, bg="white")
            canvas.pack(fill=tk.BOTH, expand=True)
            
            def resize(event):
                resized_img = img.resize((event.width, event.height), Image.Resampling.LANCZOS)
                img_tk = ImageTk.PhotoImage(resized_img)
                canvas.image = img_tk  # evitar el recolector de basura
                canvas.create_image(0, 0, anchor=tk.NW, image=img_tk)

            img_window.bind("<Configure>", resize)
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo cargar la imagen: {e}")
        
        
if __name__ == "__main__":
    root = tk.Tk()
    app = App(root)
    root.mainloop()