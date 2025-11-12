import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
import os
import tkinter as tk
from tkinter import filedialog
import time
import concurrent.futures
import threading
from queue import Queue

def clear_screen():
    """Clear the terminal screen"""
    os.system('cls' if os.name == 'nt' else 'clear')

def display_banner():
    """Display program banner"""
    print("=" * 60)
    print("           GMAIL FILE ATTACHMENT SENDER")
    print("=" * 60)

def create_button_label():
    """Create a visual button in terminal"""
    print("\n" + "═" * 40)
    print("   🗂️  ATTACH FILES BUTTON")
    print("═" * 40)

def select_files():
    """
    Open file explorer to select multiple files
    Returns list of selected file paths
    """
    # Create a root window but hide it
    root = tk.Tk()
    root.withdraw()  # Hide the main window
    root.attributes('-topmost', True)  # Bring dialog to front
    
    print("\n📁 Opening file explorer...")
    print("   • Use Ctrl+Click to select multiple files")
    print("   • Click 'Open' when done selecting")
    
    # Open file dialog for multiple file selection
    file_paths = filedialog.askopenfilenames(
        title="Select files to attach - Use Ctrl+Click for multiple files",
        filetypes=[("All files", "*.*")]
    )
    
    root.destroy()  # Clean up the tkinter window
    
    return list(file_paths)

def get_message_input():
    """
    Get message input from user
    """
    print("\n💬 Enter your message (Press Enter twice to finish):")
    print("   (Type your message and press Enter twice when done)")
    
    lines = []
    while True:
        try:
            line = input()
            if line == "" and lines:  # Empty line and we have some content
                if len(lines) > 0:
                    break
            if line != "":
                lines.append(line)
        except EOFError:
            break
    
    return "\n".join(lines)

def get_email_input(prompt="Enter recipient's Gmail address: "):
    """
    Get email input from user with basic validation
    """
    while True:
        email = input(prompt).strip()
        if email:
            if '@' in email and '.' in email:
                return email
            else:
                print("❌ Please enter a valid email address (must contain '@' and '.')")
        else:
            print("❌ Email address cannot be empty")

def send_single_email(email_data):
    """
    Send a single email - designed for concurrent execution
    """
    sender_email, sender_password, receiver_email, subject, message, attachment_paths = email_data
    
    try:
        # Create message
        msg = MIMEMultipart()
        msg['From'] = sender_email
        msg['To'] = receiver_email
        msg['Subject'] = subject
        
        # Add message body
        msg.attach(MIMEText(message, 'plain'))
        
        # Add attachments if provided
        if attachment_paths:
            for attachment_path in attachment_paths:
                if os.path.exists(attachment_path):
                    # Open the file in binary mode
                    with open(attachment_path, "rb") as attachment:
                        # Add file as application/octet-stream
                        part = MIMEBase("application", "octet-stream")
                        part.set_payload(attachment.read())
                    
                    # Encode file in ASCII characters to send by email    
                    encoders.encode_base64(part)
                    
                    # Add header as key/value pair to attachment part
                    filename = os.path.basename(attachment_path)
                    part.add_header(
                        "Content-Disposition",
                        f"attachment; filename= {filename}",
                    )
                    
                    # Add attachment to message
                    msg.attach(part)
        
        # Create SMTP session
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()  # Enable security
        server.login(sender_email, sender_password)  # Login
        
        # Send email
        text = msg.as_string()
        server.sendmail(sender_email, receiver_email, text)
        server.quit()
        
        return True, subject, None
        
    except Exception as e:
        return False, subject, str(e)

def send_gmail_with_attachments(sender_email, sender_password, receiver_email, subject, message, attachment_paths=None):
    """
    Send email using Gmail SMTP server with file attachment support
    """
    success, _, error = send_single_email((
        sender_email, sender_password, receiver_email, subject, message, attachment_paths
    ))
    
    if not success:
        print(f"❌ Error sending email: {error}")
    
    return success

class ProgressTracker:
    """Track progress of concurrent email sending"""
    def __init__(self, total):
        self.completed = 0
        self.total = total
        self.successful = 0
        self.failed = 0
        self.lock = threading.Lock()
        self.start_time = time.time()
    
    def update(self, success, subject, error=None):
        with self.lock:
            self.completed += 1
            if success:
                self.successful += 1
                status = "✅"
            else:
                self.failed += 1
                status = "❌"
            
            elapsed = time.time() - self.start_time
            rate = self.completed / elapsed if elapsed > 0 else 0
            
            print(f"{status} Email {self.completed}/{self.total}: '{subject}' "
                  f"({self.successful}✅ {self.failed}❌) "
                  f"[{rate:.1f} emails/sec]")
            
            if error:
                print(f"   Error: {error}")

def send_multiple_emails_concurrent(sender_email, sender_password, receiver_email, base_subject, message, attachment_paths=None, count=100, max_workers=10):
    """
    Send multiple emails concurrently with the same content but unique subjects
    """
    print(f"\n🔄 Starting to send {count} emails to {receiver_email}...")
    print(f"📝 Base subject: '{base_subject}'")
    print(f"🔢 Subjects will be: '{base_subject} 1', '{base_subject} 2', ..., '{base_subject} {count}'")
    print(f"⚡ Using {max_workers} concurrent workers")
    
    # Prepare email data for all emails
    email_data_list = []
    for i in range(1, count + 1):
        unique_subject = f"{base_subject} {i}"
        email_data = (
            sender_email,
            sender_password,
            receiver_email,
            unique_subject,
            message,
            attachment_paths
        )
        email_data_list.append(email_data)
    
    # Initialize progress tracker
    progress = ProgressTracker(count)
    
    print(f"\n⏳ Sending {count} emails concurrently...")
    
    # Use ThreadPoolExecutor for concurrent execution
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        # Submit all tasks
        future_to_email = {
            executor.submit(send_single_email, email_data): email_data[3]  # subject is at index 3
            for email_data in email_data_list
        }
        
        # Process completed tasks as they finish
        for future in concurrent.futures.as_completed(future_to_email):
            subject = future_to_email[future]
            try:
                success, _, error = future.result()
                progress.update(success, subject, error)
            except Exception as exc:
                progress.update(False, subject, str(exc))
    
    total_time = time.time() - progress.start_time
    print(f"\n📊 Summary:")
    print(f"   ✅ Successful: {progress.successful}")
    print(f"   ❌ Failed: {progress.failed}")
    print(f"   📨 Total sent: {progress.successful}/{count}")
    print(f"   ⏱️  Total time: {total_time:.2f} seconds")
    print(f"   🚀 Average rate: {count/total_time:.2f} emails/second")
    print(f"   📝 Subjects used: '{base_subject} 1' to '{base_subject} {count}'")
    
    return progress.successful

def main_menu():
    """Display main menu with button-like interface"""
    clear_screen()
    display_banner()
    
    # Your credentials
    sender_email = "Enter sender_emai"
    sender_password = "Enter sender_email's app password"
    default_receiver_email = "Enter receiver email"
    
    # Default subject
    subject = "Files Attachment"
    
    print(f"\n📧 From: {sender_email}")
    print(f"📨 Default To: {default_receiver_email}")
    
    while True:
        # Create the visual "button"
        create_button_label()
        print("\nOptions:")
        print("┌──────────────────────────────────────────┐")
        print("│  1. 📝 MESSAGE + ATTACHMENTS             │")
        print("│  2. 📎 ATTACHMENTS ONLY (No message)     │")
        print("│  3. ⚡ SEND 100 TIMES (CONCURRENT)       │")
        print("│  4. 🚪 EXIT                              │")
        print("└──────────────────────────────────────────┘")
        
        choice = input("\nYour choice: ").strip()
        
        if choice == '1':
            # Option 1: Message + Attachments (to default email)
            print(f"\n📝 Current subject: {subject}")
            new_subject = input("   Enter new subject (or press Enter to keep current): ").strip()
            if new_subject:
                subject = new_subject
            
            # Get message from user
            message = get_message_input()
            
            print("\n🖱️  Now select files to attach...")
            time.sleep(2)
            
            # Open file dialog to select files
            attachment_files = select_files()
            
            if attachment_files:
                print(f"\n📋 Selected {len(attachment_files)} file(s):")
                for i, file_path in enumerate(attachment_files, 1):
                    file_name = os.path.basename(file_path)
                    print(f"   {i}. {file_name}")
                
                print(f"\n💬 Message preview:")
                print("-" * 40)
                print(message if message else "[Empty message]")
                print("-" * 40)
                
                # Automatically send to default email
                print(f"\n⏳ Sending email to {default_receiver_email}...")
                
                success = send_gmail_with_attachments(
                    sender_email=sender_email,
                    sender_password=sender_password,
                    receiver_email=default_receiver_email,
                    subject=subject,
                    message=message,
                    attachment_paths=attachment_files
                )
                
                if success:
                    print("✅ Email sent successfully!")
                else:
                    print("❌ Failed to send email.")
                
                input("\nPress Enter to continue...")
            else:
                print("❌ No files selected. Email cancelled.")
                input("Press Enter to continue...")
                
        elif choice == '2':
            # Option 2: Attachments only (no message) to default email
            print(f"\n📝 Current subject: {subject}")
            new_subject = input("   Enter new subject (or press Enter to keep current): ").strip()
            if new_subject:
                subject = new_subject
            
            print("\n🖱️  Opening file explorer to select files...")
            time.sleep(2)
            
            # Open file dialog to select files
            attachment_files = select_files()
            
            if attachment_files:
                print(f"\n📋 Selected {len(attachment_files)} file(s):")
                for i, file_path in enumerate(attachment_files, 1):
                    file_name = os.path.basename(file_path)
                    print(f"   {i}. {file_name}")
                
                # Empty message for attachments only
                message = ""
                
                # Automatically send to default email
                print(f"\n⏳ Sending email to {default_receiver_email}...")
                
                success = send_gmail_with_attachments(
                    sender_email=sender_email,
                    sender_password=sender_password,
                    receiver_email=default_receiver_email,
                    subject=subject,
                    message=message,
                    attachment_paths=attachment_files
                )
                
                if success:
                    print("✅ Email sent successfully!")
                else:
                    print("❌ Failed to send email.")
                
                input("\nPress Enter to continue...")
            else:
                print("❌ No files selected.")
                input("Press Enter to continue...")
                
        elif choice == '3':
            # Option 3: Send 100 times concurrently to specific Gmail address
            print(f"\n🎯 ⚡ SEND 100 EMAILS CONCURRENTLY TO SPECIFIC GMAIL ADDRESS")
            print("-" * 50)
            
            # Get recipient's email address
            receiver_email = get_email_input("\n📧 Enter recipient's Gmail address: ")
            
            print(f"\n📝 Enter base subject (e.g., 'hello' will become 'hello 1', 'hello 2', etc.):")
            base_subject = input("   Base subject: ").strip()
            if not base_subject:
                base_subject = "Files Attachment"  # Default if empty
            
            print("\n💬 Enter message to send 100 times:")
            message = get_message_input()
            
            # Get number of concurrent workers
            print(f"\n⚡ Concurrent workers (default: 10, recommended: 5-20):")
            try:
                max_workers = int(input("   Number of concurrent workers: ").strip() or "10")
                max_workers = max(1, min(max_workers, 50))  # Limit between 1 and 50
            except ValueError:
                max_workers = 10
                print("   Using default: 10 workers")
            
            print("\n🖱️  Select files to attach (or press Enter to skip attachments)...")
            time.sleep(2)
            
            # Open file dialog to select files
            attachment_files = select_files()
            
            if attachment_files:
                print(f"\n📋 Selected {len(attachment_files)} file(s):")
                for i, file_path in enumerate(attachment_files, 1):
                    file_name = os.path.basename(file_path)
                    print(f"   {i}. {file_name}")
            else:
                print("📎 No files selected - sending without attachments")
                attachment_files = None
            
            print(f"\n📧 Sending to: {receiver_email}")
            print(f"📝 Base subject: '{base_subject}'")
            print(f"🔢 Subjects will be: '{base_subject} 1' to '{base_subject} 100'")
            print(f"⚡ Concurrent workers: {max_workers}")
            print(f"💬 Message:")
            print("-" * 40)
            print(message if message else "[Empty message]")
            print("-" * 40)
            
            # Confirm before sending 100 times
            print(f"\n⚠️  WARNING: This will send 100 emails to {receiver_email}!")
            print(f"   Each email will have a unique subject: '{base_subject} 1' to '{base_subject} 100'")
            print(f"   ⚡ Emails will be sent concurrently using {max_workers} workers")
            confirm = input("   Type 'SEND100' to confirm: ").strip()
            
            if confirm.upper() == 'SEND100':
                total_sent = send_multiple_emails_concurrent(
                    sender_email=sender_email,
                    sender_password=sender_password,
                    receiver_email=receiver_email,
                    base_subject=base_subject,
                    message=message,
                    attachment_paths=attachment_files,
                    count=100,
                    max_workers=max_workers
                )
                
                print(f"\n🎉 Bulk sending completed!")
                print(f"   Total emails successfully sent to {receiver_email}: {total_sent}/100")
                print(f"   Subjects used: '{base_subject} 1' to '{base_subject} 100'")
            else:
                print("❌ Bulk sending cancelled.")
            
            input("\nPress Enter to continue...")
                
        elif choice == '4':
            print("\n👋 Thank you for using Gmail File Sender!")
            break
        else:
            print("❌ Invalid choice. Please enter 1, 2, 3, or 4.")
            input("Press Enter to continue...")
        
        clear_screen()
        display_banner()
        print(f"\n📧 From: {sender_email}")
        print(f"📨 Default To: {default_receiver_email}")

if __name__ == "__main__":
    try:
        main_menu()
    except KeyboardInterrupt:
        print("\n\n👋 Program interrupted by user. Goodbye!")
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")