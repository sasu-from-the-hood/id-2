#!/usr/bin/env python3
"""
Edit dialog for Ethiopian ID Card Generator
Separate module for cleaner code organization
"""

import tkinter as tk
from tkinter import ttk
import os
import time


class EditDialog:
    def __init__(self, parent, entry, key, history, checkboxes, update_callback, toast_callback):
        """
        Create edit dialog for a card
        
        Args:
            parent: Parent window
            entry: History entry for the card
            key: Key in history dictionary
            history: Reference to history dictionary
            checkboxes: Reference to checkboxes dictionary
            update_callback: Callback to update preview
            toast_callback: Callback to show toast messages
        """
        self.parent = parent
        self.entry = entry
        self.key = key
        self.history = history
        self.checkboxes = checkboxes
        self.update_callback = update_callback
        self.toast_callback = toast_callback
        self.data = entry['data'].copy()
        
        # Create dialog
        self.dialog = tk.Toplevel(parent)
        self.dialog.title(f"Edit: {entry['name']}")
        self.dialog.geometry("600x550")
        self.dialog.transient(parent)
        
        # Update window to make it viewable before grabbing
        self.dialog.update_idletasks()
        
        # Try to grab focus (with error handling)
        try:
            self.dialog.grab_set()
        except:
            pass  # If grab fails, continue anyway
        
        # Main frame
        main_frame = ttk.Frame(self.dialog, padding="20")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # Title
        title_label = ttk.Label(main_frame, text=f"Edit Card: {entry['name']}", 
                               font=('Arial', 14, 'bold'))
        title_label.pack(pady=(0, 20))
        
        # Form frame
        form_frame = ttk.Frame(main_frame)
        form_frame.pack(fill=tk.BOTH, expand=True)
        
        # Create form fields
        self.fields = {}
        row = 0
        
        field_list = [
            ('name_en', 'Name (English)'),
            ('name_am', 'Name (Amharic)'),
            ('phone', 'Phone Number'),
            ('id_number', 'ID Number'),
            ('address', 'Address (English)'),
            ('address_am', 'Address (Amharic)'),
        ]
        
        for field_key, label_text in field_list:
            # Label
            label = ttk.Label(form_frame, text=label_text, font=('Arial', 10, 'bold'))
            label.grid(row=row, column=0, sticky='w', padx=5, pady=8)
            
            # Input widget
            if 'address' in field_key:
                # Text widget for address
                text_widget = tk.Text(form_frame, height=3, width=40, font=('Arial', 10))
                text_widget.grid(row=row, column=1, sticky='ew', padx=5, pady=8)
                text_widget.insert('1.0', self.data.get(field_key, ''))
                self.fields[field_key] = text_widget
            else:
                # Entry widget for other fields
                entry_widget = ttk.Entry(form_frame, width=40, font=('Arial', 10))
                entry_widget.grid(row=row, column=1, sticky='ew', padx=5, pady=8)
                entry_widget.insert(0, self.data.get(field_key, ''))
                self.fields[field_key] = entry_widget
            
            row += 1
        
        # Configure grid weights
        form_frame.columnconfigure(1, weight=1)
        
        # Buttons frame
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill=tk.X, pady=(20, 0))
        
        # Save button
        save_btn = ttk.Button(btn_frame, text="💾 Save Changes", 
                             command=self.save_changes)
        save_btn.pack(side=tk.LEFT, padx=5)
        
        # Cancel button
        cancel_btn = ttk.Button(btn_frame, text="❌ Cancel", 
                               command=self.dialog.destroy)
        cancel_btn.pack(side=tk.LEFT, padx=5)
    
    def save_changes(self):
        """Save the edited data and regenerate cards"""
        try:
            from generate_id import EthiopianIDGenerator
            
            # Get resource path function
            import sys
            def get_resource_path(relative_path):
                try:
                    base_path = sys._MEIPASS
                except Exception:
                    base_path = os.path.abspath(".")
                return os.path.join(base_path, relative_path)
            
            # Update data with new values
            for field_key, widget in self.fields.items():
                if isinstance(widget, tk.Text):
                    self.data[field_key] = widget.get('1.0', 'end-1c')
                else:
                    self.data[field_key] = widget.get()
            
            # Delete old images
            old_front = self.entry.get('front')
            old_back = self.entry.get('back')
            if old_front and os.path.exists(old_front):
                os.remove(old_front)
            if old_back and os.path.exists(old_back):
                os.remove(old_back)
            
            # Regenerate cards
            gen = EthiopianIDGenerator()
            name_clean = self.data['name_en'].replace(' ', '_')
            timestamp = time.strftime('%Y%m%d_%H%M%S')
            
            # Get save directory from parent (assuming it has save_path attribute)
            save_dir = getattr(self.parent, 'save_path', None)
            if save_dir and hasattr(save_dir, 'get'):
                save_dir = save_dir.get()
            else:
                save_dir = 'output'
            
            os.makedirs(save_dir, exist_ok=True)
            
            front_path = os.path.join(save_dir, f"{name_clean}_front_{timestamp}.png")
            back_path = os.path.join(save_dir, f"{name_clean}_back_{timestamp}.png")
            
            front_template = get_resource_path("data/photo_2025-11-11_21-48-06.jpg")
            back_template = get_resource_path("data/photo_2025-11-11_21-47-57.jpg")
            
            # Use the unique photo path from the original data
            photo_path = self.data.get('_photo_path', 'extracted_photo.png')
            if not photo_path or not os.path.exists(photo_path):
                photo_path = 'extracted_photo.png'
            
            gen.generate_front(front_template, photo_path, self.data, front_path)
            qr_data = f"ID:{self.data['id_number']},Name:{self.data['name_en']},DOB:{self.data['dob']}"
            gen.generate_back(back_template, qr_data, self.data, back_path)
            
            # Update history
            self.entry['front'] = front_path
            self.entry['back'] = back_path
            self.entry['data'] = self.data
            self.entry['name'] = self.data['name_en']
            
            # Update table display
            for item_id, checkbox_data in self.checkboxes.items():
                if checkbox_data['key'] == self.key:
                    # Get the table from parent
                    if hasattr(self.parent, 'table'):
                        self.parent.table.item(item_id, values=(
                            self.data['name_en'], 
                            self.entry['time'], 
                            '✓ Done', 
                            '✏️ Edit'
                        ))
                    break
            
            # Refresh preview
            if self.update_callback:
                self.update_callback()
            
            # Close dialog
            self.dialog.destroy()
            
            # Show success message
            if self.toast_callback:
                self.toast_callback(f"✅ Updated: {self.data['name_en']}", "success")
        
        except Exception as e:
            if self.toast_callback:
                self.toast_callback(f"Error saving: {str(e)}", "error")
            else:
                print(f"Error saving: {str(e)}")


def open_edit_dialog(parent, key, history, checkboxes, update_callback, toast_callback):
    """
    Open edit dialog for a card
    
    Args:
        parent: Parent window
        key: Key in history dictionary
        history: History dictionary
        checkboxes: Checkboxes dictionary
        update_callback: Callback to update preview
        toast_callback: Callback to show toast
    """
    if key not in history:
        return
    
    entry = history[key]
    EditDialog(parent, entry, key, history, checkboxes, update_callback, toast_callback)
