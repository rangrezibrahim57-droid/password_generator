import tkinter as tk
from tkinter import messagebox
import random
import string

# Generate Password
def generate_password():
    characters = ""
    if upper_var.get():
        characters += string.ascii_uppercase
    if lower_var.get():
        characters += string.ascii_lowercase
    if number_var.get():
        characters += string.digits
    if symbol_var.get():
        characters += string.punctuation

    if characters == "":
        messagebox.showerror("Error", "Select at least one character type!")
        return

    try:
        length = int(length_entry.get())
    except:
        messagebox.showerror("Error", "Enter valid length")
        return

    password = "".join(random.choice(characters) for _ in range(length))
    password_entry.delete(0, tk.END)
    password_entry.insert(0, password)


# GUI Window
root = tk.Tk()
root.title("Password Generator")
root.geometry("400x250")

upper_var = tk.BooleanVar()
lower_var = tk.BooleanVar()
number_var = tk.BooleanVar()
symbol_var = tk.BooleanVar()

tk.Label(root, text="Password Length:").pack(pady=5)
length_entry = tk.Entry(root)
length_entry.insert(0, "8")
length_entry.pack()

tk.Checkbutton(root, text="Uppercase (A-Z)", variable=upper_var).pack()
tk.Checkbutton(root, text="Lowercase (a-z)", variable=lower_var).pack()
tk.Checkbutton(root, text="Numbers (0-9)", variable=number_var).pack()
tk.Checkbutton(root, text="Symbols (!@#)", variable=symbol_var).pack()

tk.Button(root, text="Generate Password", command=generate_password).pack(pady=10)

tk.Label(root, text="Generated Password:").pack()
password_entry = tk.Entry(root, width=30)
password_entry.pack()

root.mainloop()