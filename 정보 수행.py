
import tkinter as tk

class Wire:
    def __init__(self, canvas, start_pin, end_pin):
        self.app = start_pin["node"].app
        self.canvas = canvas
        self.start_pin = start_pin
        self.end_pin = end_pin

        self.line = canvas.create_line(
            start_pin["x"], start_pin["y"],
            end_pin["x"], end_pin["y"],
            width=2
        )

        start_pin["wires"].append(self)
        end_pin["wires"].append(self)

        canvas.tag_bind(
            self.line,
            "<Button-1>",
            lambda e, w=self: self.app.select_object(w)
        )

    def update(self):
        self.canvas.coords(
            self.line,
            self.start_pin["x"], self.start_pin["y"],
            self.end_pin["x"], self.end_pin["y"]
        )

    def delete(self):
        if self in self.start_pin["wires"]:
            self.start_pin["wires"].remove(self)
        if self in self.end_pin["wires"]:
            self.end_pin["wires"].remove(self)
        self.canvas.delete(self.line)

    def set_selected(self, selected):

        self.canvas.itemconfig(
            self.line,
            width=4 if selected else 2
        )


class Node:
    WIDTH = 90
    HEIGHT = 60

    def __init__(self, app, x, y, node_type):
        self.app = app
        self.canvas = app.canvas

        self.x = x
        self.y = y
        self.node_type = node_type

        self.inputs = []
        self.outputs = []

        color = "#d9ecff"
        if node_type == "INPUT":
            color = "#fff0b3"
        elif node_type == "LED":
            color = "#e0e0e0"

        self.rect = self.canvas.create_rectangle(
            x, y, x + self.WIDTH, y + self.HEIGHT,
            fill=color
        )

        self.text = self.canvas.create_text(
            x + self.WIDTH / 2,
            y + self.HEIGHT / 2,
            text=node_type
        )

        self.create_pins()

        for item in (self.rect, self.text):

            self.canvas.tag_bind(
                item,
                "<ButtonPress-1>",
                self.start_drag
            )

            self.canvas.tag_bind(
                item,
                "<B1-Motion>",
                self.drag
            )

            self.canvas.tag_bind(
                item,
                "<Button-1>",
                lambda e, n=self: self.app.select_object(n),
                add="+"
            )

        if self.node_type == "INPUT":
            self.value = 0
            self.canvas.tag_bind(self.rect, "<Double-Button-1>", self.toggle_input)
            self.canvas.tag_bind(self.text, "<Double-Button-1>", self.toggle_input)
            self.update_input_visual()

    def create_pin(self, x, y, kind):
        pin_id = self.canvas.create_oval(
            x - 5, y - 5, x + 5, y + 5,
            fill="red" if kind == "output" else "black"
        )

        pin = {
            "id": pin_id,
            "kind": kind,
            "x": x,
            "y": y,
            "node": self,
            "wires": []
        }

        self.app.pin_lookup[pin_id] = pin

        self.canvas.tag_bind(pin_id, "<Button-1>", self.app.pin_clicked)

        return pin

    def create_pins(self):
        if self.node_type == "INPUT":
            self.outputs.append(
                self.create_pin(self.x + self.WIDTH, self.y + self.HEIGHT / 2, "output")
            )

        elif self.node_type == "LED":
            self.inputs.append(
                self.create_pin(self.x, self.y + self.HEIGHT / 2, "input")
            )

        elif self.node_type == "NOT":
            self.inputs.append(
                self.create_pin(self.x, self.y + self.HEIGHT / 2, "input")
            )
            self.outputs.append(
                self.create_pin(self.x + self.WIDTH, self.y + self.HEIGHT / 2, "output")
            )

        else:
            for i in range(3):
                self.inputs.append(
                    self.create_pin(self.x, self.y + 15 + i * 15, "input")
                )

            self.outputs.append(
                self.create_pin(self.x + self.WIDTH, self.y + self.HEIGHT / 2, "output")
            )

    def start_drag(self, event):
        self.drag_start_x = event.x
        self.drag_start_y = event.y

    def drag(self, event):
        dx = event.x - self.drag_start_x
        dy = event.y - self.drag_start_y

        self.drag_start_x = event.x
        self.drag_start_y = event.y

        self.x += dx
        self.y += dy

        self.canvas.move(self.rect, dx, dy)
        self.canvas.move(self.text, dx, dy)

        for pin in self.inputs + self.outputs:
            pin["x"] += dx
            pin["y"] += dy
            self.canvas.move(pin["id"], dx, dy)

        for wire in self.app.wires:
            wire.update()

    def toggle_input(self, event=None):
        if self.node_type != "INPUT":
            return

        self.value = 1 - self.value
        self.update_input_visual()
        self.app.evaluate()

    def update_input_visual(self):
        self.canvas.itemconfig(
            self.rect,
            fill="#7CFC00" if self.value else "#fff0b3"
        )

    def delete(self):
        self.canvas.delete(self.rect)
        self.canvas.delete(self.text)

        for pin in self.inputs + self.outputs:
            self.canvas.delete(pin["id"])
            self.app.pin_lookup.pop(pin["id"], None)

    def set_selected(self, selected):

        self.canvas.itemconfig(
            self.rect,
            outline="blue" if selected else "black",
            width=3 if selected else 1
        )


class Simulator:

    def __init__(self, root):
        self.root = root

        self.nodes = []
        self.wires = []
        self.pin_lookup = {}

        self.selected_output = None

        self.selected_object = None

        self.connecting_pin = None
        self.temp_line = None

        left = tk.Frame(root)
        left.pack(side=tk.LEFT, fill=tk.Y)

        for name in ["INPUT", "LED", "AND", "OR", "NOT", "XOR"]:
            tk.Button(
                left,
                text=name,
                command=lambda n=name: self.add_node(n)
            ).pack(fill=tk.X)

        self.canvas = tk.Canvas(root, bg="white", width=1000, height=700)
        self.canvas.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        self.canvas.bind("<Motion>", self.mouse_move)
        self.canvas.bind("<ButtonRelease-1>", self.empty_click)

        root.bind("<Delete>", lambda e: self.delete_selected())

    def add_node(self, node_type):
        node = Node(
            self,
            200,
            100,# + len(self.nodes) * 80,
            node_type
        )

        self.nodes.append(node)

    def pin_clicked(self, event):

        #print("clicked")

        item = self.canvas.find_withtag("current")

        #print(item)

        if not item:
            return

        pin = self.pin_lookup[item[0]]

        #print(pin["kind"])

        if pin["kind"] == "output":

            self.connecting_pin = pin

            if self.temp_line:
                self.canvas.delete(self.temp_line)

            self.temp_line = self.canvas.create_line(
                pin["x"],
                pin["y"],
                pin["x"],
                pin["y"],
                dash=(5, 3),
                state="disabled"
            )

            return

        if self.connecting_pin is None:
            return

        if len(pin["wires"]) > 0:

            self.canvas.delete(self.temp_line)

            self.temp_line = None
            self.connecting_pin = None

            return

        #print("wire create")

        wire = Wire(
            self.canvas,
            self.connecting_pin,
            pin
        )

        self.wires.append(wire)

        self.canvas.delete(self.temp_line)

        self.temp_line = None
        self.connecting_pin = None

        self.evaluate()

    def undo(self):
        if not self.history:
            return

        action, obj = self.history.pop()

        if action == "wire":
            if obj in self.wires:
                self.wires.remove(obj)
            obj.delete()

        elif action == "node":
            related = []

            for wire in self.wires:
                if (
                    wire.start_pin["node"] == obj or
                    wire.end_pin["node"] == obj
                ):
                    related.append(wire)

            for wire in related:
                if wire in self.wires:
                    self.wires.remove(wire)
                wire.delete()

            if obj in self.nodes:
                self.nodes.remove(obj)

            obj.delete()

        self.evaluate()
    
    def select_object(self, obj):

        if self.selected_object:
            self.selected_object.set_selected(False)

        self.selected_object = obj

        if obj:
            obj.set_selected(True)
    
    def empty_click(self, event):

        item = self.canvas.find_withtag("current")

        if item:
            return

        if self.selected_object:

            self.selected_object.set_selected(False)

        self.selected_object = None

        if self.temp_line:

            self.canvas.delete(self.temp_line)

            self.temp_line = None
            self.connecting_pin = None
    
    def mouse_move(self, event):

        if not self.temp_line:
            return

        self.canvas.coords(
            self.temp_line,
            self.connecting_pin["x"],
            self.connecting_pin["y"],
            event.x,
            event.y
        )

    def delete_selected(self):

        if not self.selected_object:
            return

        obj = self.selected_object

        if isinstance(obj, Wire):

            if obj in self.wires:
                self.wires.remove(obj)

            obj.delete()

        elif isinstance(obj, Node):

            dead = []

            for wire in self.wires:

                if (
                    wire.start_pin["node"] == obj
                    or
                    wire.end_pin["node"] == obj
                ):
                    dead.append(wire)

            for wire in dead:

                if wire in self.wires:
                    self.wires.remove(wire)

                wire.delete()

            if obj in self.nodes:
                self.nodes.remove(obj)

            obj.delete()

        self.selected_object = None

        self.evaluate()

    def get_input_value(self, pin):
        if not pin["wires"]:
            return 0

        wire = pin["wires"][0]
        source_node = wire.start_pin["node"]

        return self.get_node_output(source_node)

    def get_node_output(self, node):

        if node.node_type == "INPUT":
            return node.value

        if node.node_type == "LED":
            return 0

        values = []

        for pin in node.inputs:
            if pin["wires"]:
                values.append(
                    self.get_input_value(pin)
                )

        if node.node_type == "AND":

            if not values:
                return 0

            return int(all(values))

        if node.node_type == "OR":
            return int(any(values))

        if node.node_type == "NOT":

            if not values:
                return 1

            return int(not values[0])
        
        if node.node_type == "XOR":
            return sum(values) % 2

        return 0

    def evaluate(self):

        for wire in self.wires:
            value = self.get_node_output(wire.start_pin["node"])

            self.canvas.itemconfig(
                wire.line,
                fill="lime" if value else "gray"
            )

        for node in self.nodes:

            if node.node_type != "LED":
                continue

            value = self.get_input_value(node.inputs[0])

            self.canvas.itemconfig(
                node.rect,
                fill="lime" if value else "#e0e0e0"
            )


root = tk.Tk()
root.title("Logic Simulator")

Simulator(root)

root.mainloop()