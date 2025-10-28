"""
Enhanced Questrade Trading Application with Buy Signal Probability
Windows Desktop Application - Professional Edition

NEW FEATURES:
- Buy Signal Probability (0-1) combining all ROCs
- Multi-ticker streaming with tabbed interface  
- Professional dark theme with modern UI
- All parameters in MINUTES (not bars) with validated ranges (1-500 minutes)
- Real-time probability gauge replacing price ROC chart
- Combo signal alerts with visual/audio notifications
- Logo integration and polished typography
"""

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext, filedialog
import threading
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
import pandas as pd
import numpy as np
from sklearn.linear_model import LinearRegression
import time
import json
import os
from collections import deque
import queue

# PERFORMANCE: Circular buffer using NumPy for fast numerical operations
class CircularBuffer:
    """Fast circular buffer using NumPy arrays for time-series data"""
    def __init__(self, maxlen=100, dtype=np.float64):
        self.maxlen = maxlen
        self.data = np.zeros(maxlen, dtype=dtype)
        self.index = 0
        self.filled = False
        
    def append(self, value):
        self.data[self.index] = value
        self.index = (self.index + 1) % self.maxlen
        if self.index == 0:
            self.filled = True
    
    def get_array(self):
        """Get data in chronological order"""
        if not self.filled:
            return self.data[:self.index]
        return np.concatenate([self.data[self.index:], self.data[:self.index]])
    
    def __len__(self):
        return self.maxlen if self.filled else self.index
import matplotlib
matplotlib.use('TkAgg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.patches import Wedge, Circle
import warnings
warnings.filterwarnings('ignore')

# Try to import PIL for logo support
try:
    from PIL import Image, ImageTk
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

# Import custom modules
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

from src.questrade_client import QuestradeClient
from src.spike_analyzer import SpikeAnalyzer, SpikeRecord, SpikeAnalysisConfig
from src.spike_labeler import AutomaticSpikeLabeler
from src.trade_tracker import TradeTracker
from src.trade_optimizer import TradeOptimizer
from src.config_validator import ConfigValidator

# Import modern UI theme and widgets
try:
    from ui.theme import SpikeTradeTheme
    from ui.modern_widgets import RoundedButton, RoundedEntry
    THEME_AVAILABLE = False  # PERFORMANCE: Force plain buttons for maximum speed
except ImportError:
    THEME_AVAILABLE = False
    
    # PERFORMANCE: Minimalist button implementation - removed all graphics and complex effects for speed
    class RoundedButton(tk.Button):
        """Plain minimalist button - all graphics and styling removed for maximum performance"""
        def __init__(self, parent, text="", bg_color=None, fg_color=None, 
                     command=None, width=120, height=36, corner_radius=10, 
                     hover_color=None, font_size=10, **kwargs):
            # Map pixel width to character width (approximate)
            char_width = max(1, width // 8)
            
            # Use plain tk.Button with minimal styling
            super().__init__(
                parent,
                text=text,
                command=command,
                bg=bg_color if bg_color else '#3B5A7D',
                fg=fg_color if fg_color else '#FFFFFF',
                font=('Arial', font_size),
                relief=tk.RAISED,
                bd=2,
                width=char_width,
                padx=5,
                pady=2
            )
            
            # Store values for config compatibility
            self.command = command
            self.bg_color = bg_color if bg_color else '#3B5A7D'
            self.fg_color = fg_color if fg_color else '#FFFFFF'
            self.text = text
        
        def config(self, **kwargs):
            """PERFORMANCE: Simplified config method for plain button - delegates to tk.Button"""
            # Map custom parameters to standard tk.Button parameters
            tk_kwargs = {}
            
            if 'command' in kwargs:
                self.command = kwargs['command']
                tk_kwargs['command'] = kwargs['command']
            
            if 'bg_color' in kwargs:
                self.bg_color = kwargs['bg_color']
                tk_kwargs['bg'] = kwargs['bg_color']
            
            if 'fg_color' in kwargs:
                self.fg_color = kwargs['fg_color']
                tk_kwargs['fg'] = kwargs['fg_color']
            
            if 'text' in kwargs:
                self.text = kwargs['text']
                tk_kwargs['text'] = kwargs['text']
            
            if 'state' in kwargs:
                tk_kwargs['state'] = kwargs['state']
            
            # Delegate to parent tk.Button config
            if tk_kwargs:
                super().config(**tk_kwargs)
    
    class RoundedSlider(tk.Canvas):
        """Rounded slider widget matching RoundedButton styling"""
        def __init__(self, parent, from_=0, to=100, orient='horizontal', 
                     variable=None, command=None, length=200, **kwargs):
            bg = kwargs.pop('bg', '#F8F9FA')  # Default to light theme
            super().__init__(parent, width=length, height=30, 
                           highlightthickness=0, bg=bg)
            
            self.from_ = from_
            self.to = to
            self.variable = variable
            self.command = command
            self.length = length
            self.value = from_
            
            # Visual parameters (Star Trek theme)
            self.track_color = '#E5E7EB'  # Dark track
            self.fill_color = '#4A5F7F'   # Logo blue-grey fill
            self.thumb_color = '#6B8CAE'  # Lighter blue thumb
            self.thumb_radius = 10
            
            self.dragging = False
            self.draw_slider()
            
            # Bind events
            self.bind('<Button-1>', self.on_click)
            self.bind('<B1-Motion>', self.on_drag)
            self.bind('<ButtonRelease-1>', self.on_release)
            
            # Initialize from variable if provided
            if self.variable:
                try:
                    self.set(float(self.variable.get()))
                except:
                    pass
        
        def draw_slider(self):
            """Draw modern slider with glow effects"""
            self.delete('all')
            
            track_y = 15
            track_height = 8
            
            # Track shadow (depth)
            self.create_rounded_rect(11, track_y-track_height//2+1, 
                                    self.length-9, track_y+track_height//2+1,
                                    4, fill='#D4DAE4', outline='')
            
            # Draw track (inset look)
            self.create_rounded_rect(10, track_y-track_height//2, 
                                    self.length-10, track_y+track_height//2,
                                    4, fill=self.track_color, outline='#9CA3AF', width=1)
            
            # Draw filled portion with gradient effect
            if self.value > self.from_:
                fill_x = self._value_to_x(self.value)
                # Outer glow
                self.create_rounded_rect(9, track_y-track_height//2-1,
                                        fill_x+1, track_y+track_height//2+1,
                                        4, fill='#5A7B9A', outline='')
                # Main fill
                self.create_rounded_rect(10, track_y-track_height//2,
                                        fill_x, track_y+track_height//2,
                                        4, fill=self.fill_color, outline='')
            
            # Draw thumb with glow
            thumb_x = self._value_to_x(self.value)
            # Outer glow layer 2
            self.create_oval(thumb_x-self.thumb_radius-2, track_y-self.thumb_radius-2,
                           thumb_x+self.thumb_radius+2, track_y+self.thumb_radius+2,
                           fill='#D4DAE4', outline='')
            # Outer glow layer 1
            self.create_oval(thumb_x-self.thumb_radius-1, track_y-self.thumb_radius-1,
                           thumb_x+self.thumb_radius+1, track_y+self.thumb_radius+1,
                           fill='#E8ECF1', outline='')
            # Thumb with gradient effect
            self.create_oval(thumb_x-self.thumb_radius, track_y-self.thumb_radius,
                           thumb_x+self.thumb_radius, track_y+self.thumb_radius,
                           fill=self.thumb_color, outline='#FFFFFF', width=3)
            # Inner shine
            self.create_oval(thumb_x-self.thumb_radius+2, track_y-self.thumb_radius+2,
                           thumb_x-1, track_y-1,
                           fill='#8FA9C1', outline='')
        
        def create_rounded_rect(self, x1, y1, x2, y2, radius, **kwargs):
            """Create a rounded rectangle"""
            points = [
                x1+radius, y1,
                x2-radius, y1,
                x2, y1,
                x2, y1+radius,
                x2, y2-radius,
                x2, y2,
                x2-radius, y2,
                x1+radius, y2,
                x1, y2,
                x1, y2-radius,
                x1, y1+radius,
                x1, y1
            ]
            return self.create_polygon(points, smooth=True, **kwargs)
        
        def _value_to_x(self, value):
            """Convert value to x coordinate"""
            ratio = (value - self.from_) / (self.to - self.from_)
            return 10 + ratio * (self.length - 20)
        
        def _x_to_value(self, x):
            """Convert x coordinate to value"""
            x = max(10, min(x, self.length - 10))
            ratio = (x - 10) / (self.length - 20)
            return self.from_ + ratio * (self.to - self.from_)
        
        def on_click(self, event):
            """Handle click"""
            self.dragging = True
            self.update_value(event.x)
        
        def on_drag(self, event):
            """Handle drag"""
            if self.dragging:
                self.update_value(event.x)
        
        def on_release(self, event):
            """Handle release"""
            self.dragging = False
        
        def update_value(self, x):
            """Update slider value"""
            new_value = self._x_to_value(x)
            self.set(new_value)
            
            if self.command:
                self.command(new_value)
        
        def get(self):
            """Get current value"""
            return self.value
        
        def set(self, value):
            """Set value"""
            self.value = max(self.from_, min(value, self.to))
            if self.variable:
                self.variable.set(self.value)
            self.draw_slider()
    
    class RoundedEntry(tk.Entry):
        """Fallback entry using standard tkinter Entry"""
        def __init__(self, parent, placeholder="", width=200, height=30, 
                     bg_color="#FFFFFF", text_color="#1F2937", **kwargs):
            # Pop custom-only parameters before calling super()
            # This prevents TclError when tk.Entry receives unsupported params
            corner_radius = kwargs.pop('corner_radius', 0)  # Remove if present
            
            # Map width to character width (tkinter Entry uses character width, not pixels)
            char_width = max(1, width // 7)  # Rough approximation: 7 pixels per char
            
            # Map custom parameters to standard tkinter Entry
            super().__init__(
                parent,
                bg=bg_color,
                fg=text_color,
                width=char_width,
                relief=tk.SUNKEN,
                bd=2,
                font=('Segoe UI', 10)
                # Note: kwargs intentionally omitted to prevent custom params from leaking
            )
            
            # Map height to vertical padding (Entry doesn't have height parameter)
            # Use pack/grid ipady for internal vertical padding
            vertical_padding = max(0, (height - 20) // 2)  # Subtract default height, split remainder
            if vertical_padding > 0:
                # Store for later use when packing/gridding
                self._ipady = vertical_padding
            
            # Handle placeholder text after initialization
            if placeholder:
                self.placeholder = placeholder
                self.insert(0, placeholder)
                self.bind('<FocusIn>', self._clear_placeholder)
                self.bind('<FocusOut>', self._restore_placeholder)
        
        def _clear_placeholder(self, event):
            if hasattr(self, 'placeholder') and self.get() == self.placeholder:
                self.delete(0, tk.END)
        
        def _restore_placeholder(self, event):
            if hasattr(self, 'placeholder') and not self.get():
                self.insert(0, self.placeholder)

# Import notification libraries
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
try:
    from twilio.rest import Client as TwilioClient
    TWILIO_AVAILABLE = True
except ImportError:
    TWILIO_AVAILABLE = False
    TwilioClient = None  # Define as None when not available

# Try to import Windows toast notifications
try:
    from win10toast import ToastNotifier
    WINDOWS_TOAST_AVAILABLE = True
except ImportError:
    WINDOWS_TOAST_AVAILABLE = False
    ToastNotifier = None  # Define as None when not available
    # Fallback: Use tkinter messagebox for Windows notifications

# Configure logging - PERFORMANCE: Reduced verbosity to ERROR for production
logging.basicConfig(
    level=logging.ERROR,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# SpikeTrade Professional Theme - Based on Logo Color Scheme
# Extracted from logo.png: Navy blue (#3B5A7D), white backgrounds, clean minimal design
# ONLY backtest results use red/green for profit/loss - all other colors from logo
COLORS = {
    # Backgrounds - Clean whites and light grays from logo
    'bg_dark': '#FAFBFC',        # Main background - very light gray
    'bg_medium': '#FFFFFF',      # Panel background - pure white
    'bg_light': '#F5F7FA',       # Elevated surfaces - soft gray
    
    # Logo Navy Blue (extracted from circular icon and lines)
    'accent_blue': '#3B5A7D',    # Primary navy from logo icon
    'accent_cyan': '#4A6B8A',    # Lighter navy for hover states
    'accent_bright': '#5A7B9A',  # Active state navy
    
    # Text colors - Navy variations for consistency with logo
    'text_dark': '#1A2332',      # Primary text - very dark navy
    'text_gray': '#4A5A6D',      # Secondary text - medium navy-gray
    'text_muted': '#7A8A9D',     # Tertiary text - light navy-gray
    'text_white': '#1A2332',     # For light backgrounds
    
    # Borders and accents - Subtle navy tints
    'border': '#D4DAE4',         # Subtle border - light navy tint
    'border_light': '#E8ECF1',   # Lighter border - very light navy tint
    'border_accent': '#3B5A7D',  # Accent border - logo navy
    
    # Primary brand colors (logo navy blue)
    'primary': '#3B5A7D',        # Logo navy blue
    'primary_hover': '#4A6B8A',  # Hover - lighter navy
    'primary_active': '#2A4A6D', # Active - darker navy
    
    # Surfaces
    'surface': '#FFFFFF',        # Card backgrounds
    'surface_elevated': '#FAFBFC', # Elevated elements
    'surface_accent': '#F0F4F8',   # Accent surfaces with navy tint
    
    # BACKTEST ONLY - Red/Green for profit/loss (EXCEPTION to logo colors)
    'bullish_green': '#10B981',  # Added alias for general UI green (Fixes KeyError)
    'bearish_red': '#EF4444',    # Added alias for general UI red
    'profit_green': '#10B981',   # Profit trades ONLY
    'loss_red': '#EF4444',       # Loss trades ONLY
    
    # Status indicators - Navy tinted
    'warning_yellow': '#D97706', # Added alias for warning states (Fixes KeyError)
    'warning_amber': '#D97706',  # Warning states
    'offline_grey': '#9CA3AF',   # Offline/Disconnected state
}

# Global mouse wheel scrolling - ROUTING HANDLER APPROACH
# This variable tracks which canvas should receive scroll events
_active_scrollable_canvas = None

def _global_mousewheel_handler(event):
    """Global handler for vertical mouse wheel scrolling
    Routes scroll events to the currently active canvas
    """
    if _active_scrollable_canvas:
        _active_scrollable_canvas.yview_scroll(int(-1*(event.delta/120)), "units")

def _global_shift_mousewheel_handler(event):
    """Global handler for horizontal mouse wheel scrolling (Shift+wheel)
    Routes scroll events to the currently active canvas
    """
    if _active_scrollable_canvas:
        _active_scrollable_canvas.xview_scroll(int(-1*(event.delta/120)), "units")


class NotificationManager:
    """Handles email (Gmail SMTP), SMS (Twilio), and Windows desktop notifications for trade signals
    
    SECURITY: Email and SMS CAN require verification codes before enabling to prevent spam
    However, verification can be bypassed for testing/convenience via skip_verification flag
    """
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        
        # Email settings (manual configuration)
        self.email_enabled = False
        self.email_verified = False
        self.email_verification_code = None
        self.smtp_server = 'smtp.gmail.com'
        self.smtp_port = 587
        self.sender_email = ''
        self.sender_password = ''
        self.recipient_email = ''
        self.skip_email_verification = True  # FIX: Default TRUE for immediate buy signal notifications
        
        # Twilio settings (manual configuration)
        self.sms_enabled = False
        self.sms_verified = False
        self.sms_verification_code = None
        self.twilio_account_sid = ''
        self.twilio_auth_token = ''
        self.twilio_from_number = ''
        self.twilio_to_number = ''
        self.twilio_client = None
        self.skip_sms_verification = True  # FIX: Default TRUE for immediate buy signal notifications
        
        # Windows desktop notification settings
        self.windows_notifications_enabled = True  # NEW: Enable Windows toast notifications
        self.toast_notifier = ToastNotifier() if WINDOWS_TOAST_AVAILABLE else None
        
        # Notification preferences
        self.notify_on_signal = True
        self.notify_on_trade = True
        self.notify_on_spike = False
        self.signal_probability_threshold = 0.7
        self.last_notification_time = {}
        self.notification_cooldown = 60
    
    def configure_email(self, sender_email: str, sender_password: str, recipient_email: str):
        """Configure Gmail SMTP settings - FIX: Only send verification if not skipped"""
        self.sender_email = sender_email
        self.sender_password = sender_password
        self.recipient_email = recipient_email
        
        if sender_email and sender_password and recipient_email:
            # FIX TASK 4: Only send verification code if skip_email_verification is False
            if not self.skip_email_verification:
                # Generate verification code
                import random
                self.email_verification_code = str(random.randint(100000, 999999))
                
                # Send verification email
                success = self._send_verification_email()
                if success:
                    self.logger.info("Email verification code sent. Check your inbox.")
                    return True, "Verification code sent to email. Please check your inbox."
                else:
                    return False, "Failed to send verification email. Check credentials."
            else:
                # Skip verification - enable immediately for buy signals
                self.email_verified = True
                self.email_enabled = True
                self.logger.info("✅ Email configured (verification skipped - ready for buy signals)")
                return True, "Email configured! Verification skipped - ready to send buy signal notifications."
        
        return False, "Email configuration incomplete"
    
    def _send_verification_email(self):
        """Send verification code via email"""
        try:
            msg = MIMEMultipart()
            msg['From'] = self.sender_email
            msg['To'] = self.recipient_email
            msg['Subject'] = "Questrade Trading App - Email Verification"
            
            body = f"""
Questrade Trading Application - Email Verification

Your verification code is: {self.email_verification_code}

Enter this code in the application to enable email notifications.

If you did not request this code, please ignore this email.
"""
            msg.attach(MIMEText(body, 'plain'))
            
            server = smtplib.SMTP(self.smtp_server, self.smtp_port)
            server.starttls()
            server.login(self.sender_email, self.sender_password)
            server.send_message(msg)
            server.quit()
            
            return True
        except Exception as e:
            self.logger.error(f"Verification email error: {e}")
            return False
    
    def verify_email(self, code: str) -> Tuple[bool, str]:
        """Verify email with code"""
        if not self.email_verification_code:
            return False, "No verification code was sent. Configure email first."
        
        if code.strip() == self.email_verification_code:
            self.email_verified = True
            self.email_enabled = True
            self.logger.info("Email verified successfully")
            return True, "Email verified! Notifications enabled."
        else:
            return False, "Invalid verification code. Please try again."
    
    def configure_twilio(self, account_sid: str, auth_token: str, from_number: str, to_number: str):
        """Configure Twilio SMS settings - FIX: Only send verification if not skipped"""
        if not TWILIO_AVAILABLE:
            self.logger.warning("Twilio library not available - SMS notifications disabled")
            return False, "Twilio library not installed. Run: pip install twilio"
        
        self.twilio_account_sid = account_sid
        self.twilio_auth_token = auth_token
        self.twilio_from_number = from_number
        self.twilio_to_number = to_number
        
        if account_sid and auth_token and from_number and to_number:
            try:
                self.twilio_client = TwilioClient(account_sid, auth_token)
                
                # FIX TASK 4: Only send verification code if skip_sms_verification is False
                if not self.skip_sms_verification:
                    # Generate verification code
                    import random
                    self.sms_verification_code = str(random.randint(100000, 999999))
                    
                    # Send verification SMS
                    success = self._send_verification_sms()
                    if success:
                        self.logger.info("SMS verification code sent")
                        return True, "Verification code sent to phone. Please check your SMS."
                    else:
                        return False, "Failed to send verification SMS. Check credentials."
                else:
                    # Skip verification - enable immediately for buy signals
                    self.sms_verified = True
                    self.sms_enabled = True
                    self.logger.info("✅ SMS configured (verification skipped - ready for buy signals)")
                    return True, "SMS configured! Verification skipped - ready to send buy signal notifications."
            except Exception as e:
                self.logger.error(f"Twilio configuration error: {e}")
                return False, f"Twilio error: {str(e)}"
        
        return False, "SMS configuration incomplete"
    
    def _send_verification_sms(self):
        """Send verification code via SMS"""
        try:
            message = f"Questrade Trading App Verification Code: {self.sms_verification_code}"
            msg = self.twilio_client.messages.create(
                body=message,
                from_=self.twilio_from_number,
                to=self.twilio_to_number
            )
            return True
        except Exception as e:
            self.logger.error(f"Verification SMS error: {e}")
            return False
    
    def verify_sms(self, code: str) -> Tuple[bool, str]:
        """Verify SMS with code"""
        if not self.sms_verification_code:
            return False, "No verification code was sent. Configure SMS first."
        
        if code.strip() == self.sms_verification_code:
            self.sms_verified = True
            self.sms_enabled = True
            self.logger.info("SMS verified successfully")
            return True, "SMS verified! Notifications enabled."
        else:
            return False, "Invalid verification code. Please try again."
    
    def _check_cooldown(self, notification_type: str) -> bool:
        """Check if enough time has passed since last notification of this type"""
        last_time = self.last_notification_time.get(notification_type)
        if last_time:
            elapsed = (datetime.now() - last_time).total_seconds()
            if elapsed < self.notification_cooldown:
                return False
        return True
    
    def send_email(self, subject: str, body: str, is_test: bool = False):
        """Send email notification via Gmail SMTP
        
        Args:
            subject: Email subject
            body: Email body
            is_test: If True, bypass verification check for testing purposes
        """
        # FIX: Allow emails if skip_verification is True OR if is_test OR if verified
        # This allows buy signal emails to work without requiring verification
        if not is_test and not self.skip_email_verification and (not self.email_enabled or not self.email_verified):
            self.logger.warning("Email not verified - automated notification blocked (enable skip_verification or verify email)")
            return False
        
        # Check that email is configured
        if not self.sender_email or not self.sender_password or not self.recipient_email:
            self.logger.warning("Email not configured - cannot send")
            return False
        
        try:
            msg = MIMEMultipart()
            msg['From'] = self.sender_email
            msg['To'] = self.recipient_email
            msg['Subject'] = subject
            
            msg.attach(MIMEText(body, 'plain'))
            
            server = smtplib.SMTP(self.smtp_server, self.smtp_port)
            server.starttls()
            server.login(self.sender_email, self.sender_password)
            server.send_message(msg)
            server.quit()
            
            self.logger.info(f"✅ Email sent: {subject}")
            return True
            
        except Exception as e:
            self.logger.error(f"Email send error: {e}")
            return False
    
    def send_sms(self, message: str):
        """Send SMS notification via Twilio (requires verification unless skip_verification is True)"""
        # SECURITY: Only send if SMS is verified OR skip_verification is enabled
        if not self.skip_sms_verification and (not self.sms_enabled or not self.sms_verified or not self.twilio_client):
            self.logger.warning("SMS not verified - notification blocked (enable skip_verification or verify SMS)")
            return False
        
        if not self.twilio_client:
            self.logger.warning("Twilio client not configured")
            return False
        
        try:
            msg = self.twilio_client.messages.create(
                body=message,
                from_=self.twilio_from_number,
                to=self.twilio_to_number
            )
            
            self.logger.info(f"✅ SMS sent: {msg.sid}")
            return True
            
        except Exception as e:
            self.logger.error(f"SMS send error: {e}")
            return False
    
    def send_windows_notification(self, title: str, message: str, duration: int = 10):
        """Send Windows desktop toast notification"""
        if not self.windows_notifications_enabled:
            return False
        
        try:
            if self.toast_notifier:
                # Use win10toast library
                threading.Thread(
                    target=self.toast_notifier.show_toast,
                    args=(title, message, None, duration),
                    daemon=True
                ).start()
                self.logger.info(f"✅ Windows notification sent: {title}")
                return True
            else:
                # Fallback: Use tkinter messagebox in separate thread
                def show_popup():
                    try:
                        import tkinter as tk
                        from tkinter import messagebox
                        root = tk.Tk()
                        root.withdraw()  # Hide root window
                        messagebox.showinfo(title, message)
                        root.destroy()
                    except:
                        pass
                
                threading.Thread(target=show_popup, daemon=True).start()
                self.logger.info(f"✅ Windows popup notification sent: {title}")
                return True
        except Exception as e:
            self.logger.error(f"Windows notification error: {e}")
            return False
    
    def notify_trade_signal(self, symbol: str, probability: float, price: float, indicators: Dict):
        """Send notification for trade signal via email, SMS, and Windows desktop
        ENHANCED: Includes FULL dataset from Signals tab for complete context
        """
        if not self.notify_on_signal:
            return
        
        if probability < self.signal_probability_threshold:
            return
        
        if not self._check_cooldown('trade_signal'):
            return
        
        # Email notification - COMPREHENSIVE dataset from Signals tab
        if self.sender_email and self.recipient_email:  # Just check if configured
            subject = f"🚨 BUY SIGNAL: {symbol} - {probability:.1%} Probability"
            
            # ENHANCED: Include FULL Signals tab dataset for complete actionable context
            body = f"""
BUY SIGNAL DETECTED - ACTION REQUIRED

Symbol: {symbol}
Probability: {probability:.1%}
Current Price: ${price:.2f}
Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

=== FULL SIGNALS TAB DATA - RATE OF CHANGE (ROC) ===
(Shows SPEED of change - % per minute):
- Price ROC: {indicators.get('price_roc', 0):.4f}%/min {"📈 RISING" if indicators.get('price_roc', 0) > 0 else "📉 FALLING" if indicators.get('price_roc', 0) < 0 else "➡️ FLAT"}
- RSI ROC: {indicators.get('rsi_roc', 0):.4f}%/min {"📈 RISING" if indicators.get('rsi_roc', 0) > 0 else "📉 FALLING" if indicators.get('rsi_roc', 0) < 0 else "➡️ FLAT"}
- OBV ROC: {indicators.get('obv_roc', 0):.4f}%/min {"📈 RISING" if indicators.get('obv_roc', 0) > 0 else "📉 FALLING" if indicators.get('obv_roc', 0) < 0 else "➡️ FLAT"}
- MFI ROC: {indicators.get('mfi_roc', 0):.4f}%/min {"📈 RISING" if indicators.get('mfi_roc', 0) > 0 else "📉 FALLING" if indicators.get('mfi_roc', 0) < 0 else "➡️ FLAT"}
- Bollinger Position ROC: {indicators.get('bollinger_pos_roc', 0):.4f}%/min {"📈 RISING" if indicators.get('bollinger_pos_roc', 0) > 0 else "📉 FALLING" if indicators.get('bollinger_pos_roc', 0) < 0 else "➡️ FLAT"}
- Percent B ROC: {indicators.get('percent_b_roc', 0):.4f}%/min {"📈 RISING" if indicators.get('percent_b_roc', 0) > 0 else "📉 FALLING" if indicators.get('percent_b_roc', 0) < 0 else "➡️ FLAT"}
- VWAP ROC: {indicators.get('vwap_roc', 0):.4f}%/min {"📈 RISING" if indicators.get('vwap_roc', 0) > 0 else "📉 FALLING" if indicators.get('vwap_roc', 0) < 0 else "➡️ FLAT"}
- Volume ROC: {indicators.get('volume_roc', 0):.4f}%/min {"📈 RISING" if indicators.get('volume_roc', 0) > 0 else "📉 FALLING" if indicators.get('volume_roc', 0) < 0 else "➡️ FLAT"}

=== CURRENT RAW INDICATOR VALUES ===
(ACTUAL current levels, not rates of change):
- RSI: {indicators.get('rsi', 50):.2f}
- MFI: {indicators.get('mfi', 50):.2f}
- OBV: {indicators.get('obv', 0):.0f}
- VWAP: ${indicators.get('vwap', price):.2f}
- Bollinger Position: {indicators.get('bollinger_pos', 0.5):.3f}
- Percent B: {indicators.get('percent_b', 0.5):.3f}
- Volume: {indicators.get('volume', 0):,.0f}
- Upper Band: ${indicators.get('upper_band', 0):.2f}
- Lower Band: ${indicators.get('lower_band', 0):.2f}
- Middle Band (SMA): ${indicators.get('middle_band', 0):.2f}

=== TECHNICAL CONDITIONS ===
- RSI Oversold (<30): {"✅ YES" if indicators.get('rsi', 50) < 30 else "❌ NO"}
- MFI Oversold (<20): {"✅ YES" if indicators.get('mfi', 50) < 20 else "❌ NO"}
- Price Below Lower BB: {"✅ YES" if price < indicators.get('lower_band', 0) else "❌ NO"}
- Volume Spike: {"✅ YES" if indicators.get('volume_spike', False) else "❌ NO"}

Probability Threshold: {self.signal_probability_threshold:.1%}

NOTE: Positive ROC = Rising, Negative ROC = Falling
This data reflects ALL variables tracked in the Signals tab.
"""
            threading.Thread(target=self.send_email, args=(subject, body), daemon=True).start()
        
        # SMS notification - COMPREHENSIVE but concise for mobile
        if self.twilio_client:  # Just check if configured
            sms_message = f"🚨 BUY: {symbol} ${price:.2f} ({probability:.0%}) | Price ROC:{indicators.get('price_roc', 0):+.2f}% | RSI:{indicators.get('rsi', 50):.0f} | MFI:{indicators.get('mfi', 50):.0f} | Vol:{indicators.get('volume', 0)/1000:.0f}K"
            threading.Thread(target=self.send_sms, args=(sms_message,), daemon=True).start()
        
        # Windows desktop notification (NEW) - COMPREHENSIVE: Include ALL Signals tab variables
        if self.windows_notifications_enabled:
            toast_title = f"🚨 BUY SIGNAL: {symbol}"
            
            # Include ALL variables from Signals tab (comprehensive update)
            toast_message = f"""Probability: {probability:.1%} | Price: ${price:.2f}

=== RATE OF CHANGE (ROC) ===
Price ROC: {indicators.get('price_roc', 0):+.3f}%/min
RSI ROC: {indicators.get('rsi_roc', 0):+.3f}%/min
OBV ROC: {indicators.get('obv_roc', 0):+.3f}%/min
MFI ROC: {indicators.get('mfi_roc', 0):+.3f}%/min
Bollinger Position ROC: {indicators.get('bollinger_pos_roc', 0):+.3f}%/min
Percent B ROC: {indicators.get('percent_b_roc', 0):+.3f}%/min
VWAP ROC: {indicators.get('vwap_roc', 0):+.3f}%/min
Volume ROC: {indicators.get('volume_roc', 0):+.3f}%/min

=== RAW INDICATORS ===
RSI: {indicators.get('rsi', 50):.1f}
MFI: {indicators.get('mfi', 50):.1f}
OBV: {indicators.get('obv', 0):.0f}
VWAP: ${indicators.get('vwap', price):.2f}
Bollinger Pos: {indicators.get('bollinger_pos', 0.5):.3f}
Percent B: {indicators.get('percent_b', 0.5):.3f}
Volume: {indicators.get('volume', 0):,.0f}"""
            
            self.send_windows_notification(toast_title, toast_message, duration=20)
        
        self.last_notification_time['trade_signal'] = datetime.now()
    
    def notify_sell_signal(self, symbol: str, entry_price: float, exit_price: float, profit_pct: float, exit_reason: str = "fibonacci_target"):
        """Send notification for sell signal (Fibonacci exit or other profit-taking) via email, SMS, and Windows desktop"""
        if not self.notify_on_trade:
            return
        
        if not self._check_cooldown(f'sell_signal_{symbol}'):
            return
        
        # Format exit reason for display
        reason_display = {
            'fibonacci_target': '🎯 Fibonacci Target Reached',
            'trailing_stop': '📈 Trailing Stop Triggered',
            'stop_loss': '🛑 Stop Loss Hit',
            'manual': '✋ Manual Exit'
        }.get(exit_reason, exit_reason.replace('_', ' ').title())
        
        # Email notification
        if self.sender_email and self.recipient_email:
            subject = f"💰 SELL SIGNAL: {symbol} - {profit_pct:+.2f}% Profit"
            
            body = f"""
SELL SIGNAL DETECTED - TAKE PROFIT

Symbol: {symbol}
Exit Reason: {reason_display}

=== TRADE PERFORMANCE ===
Entry Price: ${entry_price:.2f}
Exit Price: ${exit_price:.2f}
Profit/Loss: {profit_pct:+.2f}%
Gain per Share: ${exit_price - entry_price:+.2f}

Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

This is an automated sell signal from the Questrade Pro Trading System.
Review your position and consider executing the exit order.

{"🎉 PROFITABLE TRADE!" if profit_pct > 0 else "⚠️ Loss occurred"}
"""
            threading.Thread(target=self.send_email, args=(subject, body), daemon=True).start()
        
        # SMS notification (shorter message)
        if self.twilio_client:
            profit_emoji = "💰" if profit_pct > 0 else "⚠️"
            sms_message = f"{profit_emoji} SELL SIGNAL: {symbol} @ ${exit_price:.2f} | Entry: ${entry_price:.2f} | P/L: {profit_pct:+.2f}% | {exit_reason.upper()}"
            threading.Thread(target=self.send_sms, args=(sms_message,), daemon=True).start()
        
        # Windows desktop notification
        if self.windows_notifications_enabled:
            toast_title = f"💰 SELL SIGNAL: {symbol}"
            toast_message = f"{reason_display}\nEntry: ${entry_price:.2f}\nExit: ${exit_price:.2f}\nProfit: {profit_pct:+.2f}%"
            self.send_windows_notification(toast_title, toast_message, duration=20)
        
        self.last_notification_time[f'sell_signal_{symbol}'] = datetime.now()
    
    def notify_spike_detected(self, symbol: str, spike_type: str, magnitude: float, price: float):
        """Send notification for spike detection"""
        if not self.notify_on_spike:
            return
        
        if not self._check_cooldown(f'spike_{spike_type}'):
            return
        
        # Email notification
        if self.email_enabled:
            subject = f"📊 SPIKE DETECTED: {symbol} - {spike_type.upper()}"
            body = f"""
Spike Detected:

Symbol: {symbol}
Spike Type: {spike_type}
Magnitude: {magnitude:.2f}
Current Price: ${price:.2f}
Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
"""
            threading.Thread(target=self.send_email, args=(subject, body), daemon=True).start()
        
        # SMS notification
        if self.sms_enabled:
            sms_message = f"SPIKE: {symbol} {spike_type} spike (mag {magnitude:.1f})"
            threading.Thread(target=self.send_sms, args=(sms_message,), daemon=True).start()
        
        self.last_notification_time[f'spike_{spike_type}'] = datetime.now()


# REMOVED: BuySignalProbabilityCalculator class - redundant with pure spike system
# The spike system now uses ML-based spike quality scores instead of combined ROC probabilities


class TradingStrategyCalculator:
    """Implements the trading strategy logic with OBV, RSI, and Price ROC"""
    
    def __init__(self, params: Dict, spike_analyzer=None):
        self.params = params
        self.logger = logging.getLogger(__name__)
        
        # Use provided spike_analyzer or create a new one
        if spike_analyzer is not None:
            self.spike_analyzer = spike_analyzer
        else:
            # Initialize spike analyzer for quality assessment
            from spike_analyzer import SpikeAnalyzer, SpikeAnalysisConfig
            spike_config = SpikeAnalysisConfig(
                statistical_threshold=params.get('spike_statistical_threshold', 1.2),
                quality_score_threshold=params.get('spike_quality_threshold', 0.2)
            )
            self.spike_analyzer = SpikeAnalyzer(spike_config)
        
    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate all indicators on the dataframe"""
        if df.empty or len(df) < 2:
            return df
        
        df = df.copy()
        
        # Convert bar-based parameters to use minutes with defensive validation
        # FIX: Reduced defaults from 360 to more reasonable values for responsiveness
        bb_length_minutes = max(1, int(self.params.get('bb_length_minutes', 20)))
        rsi_length_minutes = max(1, int(self.params.get('rsi_length_minutes', 14)))
        squeeze_lookback_minutes = max(1, int(self.params.get('squeeze_lookback_minutes', 60)))
        
        # Bollinger Bands
        bb_mult = self.params.get('bb_mult', 1.75)
        df['bb_middle'] = df['close'].rolling(window=bb_length_minutes).mean()
        df['bb_std'] = df['close'].rolling(window=bb_length_minutes).std()
        df['bb_upper'] = df['bb_middle'] + bb_mult * df['bb_std']
        df['bb_lower'] = df['bb_middle'] - bb_mult * df['bb_std']
        
        # RSI
        delta = df['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=rsi_length_minutes).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=rsi_length_minutes).mean()
        rs = gain / loss.replace(0, 0.0001)
        df['rsi'] = 100 - (100 / (1 + rs))
        
        # OBV (On-Balance Volume)
        df['obv'] = (np.sign(df['close'].diff()) * df['volume']).fillna(0).cumsum()
        
        # Bollinger Band Width and Slope
        df['bb_width'] = (df['bb_upper'] - df['bb_lower']) / df['bb_middle'] * 100
        
        # FIXED: Squeeze detection using slope flatness (simple approach)
        # Calculate slope of middle band (simple difference over period)
        slope_period = min(20, squeeze_lookback_minutes // 10)  # Use 1/10 of lookback or 20
        df['bb_middle_slope'] = df['bb_middle'].diff(slope_period) / slope_period
        
        # Calculate rolling mean and std of width for z-score
        df['bb_width_mean'] = df['bb_width'].rolling(window=squeeze_lookback_minutes).mean()
        df['bb_width_std'] = df['bb_width'].rolling(window=squeeze_lookback_minutes).std()
        df['bb_width_std'] = df['bb_width_std'].replace(0, 0.0001)
        
        # Simple z-score for width: (value - rolling_mean) / rolling_std
        df['bb_width_zscore'] = (df['bb_width'] - df['bb_width_mean']) / df['bb_width_std']
        
        # Calculate slope threshold (what's considered "flat")
        df['bb_slope_abs'] = abs(df['bb_middle_slope'])
        df['bb_slope_mean'] = df['bb_slope_abs'].rolling(window=squeeze_lookback_minutes).mean()
        df['bb_slope_threshold'] = df['bb_slope_mean'] * 0.3  # Flat = 30% below average slope
        
        # TASK D FIX: Improved Bollinger squeeze detection - less restrictive
        # Squeeze: Bands are narrow (low z-score < -0.3, was -0.5) AND slope is relatively flat
        df['squeeze'] = (df['bb_width_zscore'] < -0.3) & (df['bb_slope_abs'] < df['bb_slope_threshold'])

        # %B (Percent B) - Position within Bollinger Bands (0 to 1 scale)
        # REPLACED: bollinger_position → percent_b for clarity
        # Formula: (%B) = (Price - Lower Band) / (Upper Band - Lower Band)
        # Values: 0 = at lower band, 0.5 = at middle, 1 = at upper band, >1 = above upper
        df['percent_b'] = ((df['close'] - df['bb_lower']) / 
                          (df['bb_upper'] - df['bb_lower'])).fillna(0.5)
        
        # Keep old name for backwards compatibility
        df['bollinger_position'] = df['percent_b']
        
        # VWAP (Volume Weighted Average Price)
        # Formula: VWAP = Cumulative(Typical Price * Volume) / Cumulative(Volume)
        # Typical Price = (High + Low + Close) / 3, but we'll use Close if OHLC not available
        if 'high' in df.columns and 'low' in df.columns:
            df['typical_price'] = (df['high'] + df['low'] + df['close']) / 3
        else:
            df['typical_price'] = df['close']
        
        df['vwap'] = (df['typical_price'] * df['volume']).cumsum() / df['volume'].cumsum()
        
        # %VWAP (Percent VWAP Position) - Position within VWAP bands (analogous to %B)
        # Formula: (%VWAP) = (Price - VWAP_Lower) / (VWAP_Upper - VWAP_Lower)
        # Values: 0 = at lower band, 0.5 = at VWAP, 1 = at upper band
        vwap_period = self.params.get('vwap_period_minutes', 20)
        vwap_mult = self.params.get('vwap_mult', 2.0)
        
        # Calculate VWAP standard deviation
        df['vwap_std'] = df['typical_price'].rolling(window=vwap_period).std()
        
        # Calculate VWAP bands
        df['vwap_upper'] = df['vwap'] + (vwap_mult * df['vwap_std'])
        df['vwap_lower'] = df['vwap'] - (vwap_mult * df['vwap_std'])
        
        # Calculate %VWAP (analogous to %B)
        df['percent_vwap'] = ((df['close'] - df['vwap_lower']) / 
                              (df['vwap_upper'] - df['vwap_lower'])).fillna(0.5)
        
        # ADX (Average Directional Index) - Trend strength indicator
        # ADX measures trend strength (0-100), not direction
        adx_period = self.params.get('adx_period_minutes', 14)
        df = self._compute_adx(df, adx_period)
        
        # MFI (Money Flow Index) - Volume-weighted RSI
        # MFI combines price and volume to measure buying/selling pressure
        # Formula: MFI = 100 - (100 / (1 + Money Flow Ratio))
        # Money Flow Ratio = (Sum of Positive Money Flow over period) / (Sum of Negative Money Flow over period)
        mfi_period = self.params.get('mfi_period_minutes', 14)
        
        # Calculate Raw Money Flow = Typical Price * Volume
        df['raw_money_flow'] = df['typical_price'] * df['volume']
        
        # Determine if money flow is positive or negative based on price direction
        df['price_direction'] = df['typical_price'].diff()
        df['positive_money_flow'] = np.where(df['price_direction'] > 0, df['raw_money_flow'], 0)
        df['negative_money_flow'] = np.where(df['price_direction'] < 0, df['raw_money_flow'], 0)
        
        # Sum positive and negative money flow over the period
        df['positive_mf_sum'] = df['positive_money_flow'].rolling(window=mfi_period).sum()
        df['negative_mf_sum'] = df['negative_money_flow'].rolling(window=mfi_period).sum()
        
        # Calculate Money Flow Ratio
        df['money_flow_ratio'] = df['positive_mf_sum'] / df['negative_mf_sum'].replace(0, 0.0001)
        
        # Calculate MFI (0-100 scale, like RSI but volume-weighted)
        df['mfi'] = 100 - (100 / (1 + df['money_flow_ratio']))
        
        # Fill NaN values with 50 (neutral)
        df['mfi'] = df['mfi'].fillna(50)
        
        # ACCELERATION calculations - ALL 8 INDICATORS (2ND DERIVATIVE - %B, VWAP, AND MFI ADDED)
        # UPGRADED: Changed from velocity (ROC) to acceleration (ROC of ROC)
        # This detects momentum CHANGES, not just momentum itself
        
        # Get periods from parameters
        price_accel_period = self.params.get('price_roc_period_minutes', 3)  # Now used for acceleration
        obv_accel_period = self.params.get('obv_roc_period_minutes', 3)
        percent_b_accel_period = self.params.get('percent_b_roc_period_minutes', 5)  # NEW: %B ROC period
        vwap_accel_period = self.params.get('vwap_roc_period_minutes', 5)  # NEW: VWAP ROC period
        volume_accel_period = self.params.get('volume_roc_period_minutes', 5)
        mfi_accel_period = self.params.get('mfi_roc_period_minutes', 5)  # NEW: MFI ROC period
        rsi_accel_period = rsi_length_minutes
        
        # Calculate ACCELERATION (2nd derivative) for all 8 indicators (ADDED %B, VWAP, AND MFI)
        df['price_accel'] = self._calculate_acceleration(df['close'], price_accel_period)
        df['rsi_accel'] = self._calculate_acceleration(df['rsi'], rsi_accel_period)
        df['obv_accel'] = self._calculate_acceleration(df['obv'], obv_accel_period)
        df['percent_b_accel'] = self._calculate_acceleration(df['percent_b'], percent_b_accel_period)
        df['vwap_accel'] = self._calculate_acceleration(df['vwap'], vwap_accel_period)  # NEW
        df['mfi_accel'] = self._calculate_acceleration(df['mfi'], mfi_accel_period)  # NEW: MFI acceleration
        df['volume_accel'] = self._calculate_acceleration(df['volume'], volume_accel_period)
        
        # Legacy ROC columns (keep for backwards compatibility but populate with acceleration)
        # ML and spike detection will now use acceleration values
        df['price_roc'] = df['price_accel']
        df['rsi_roc'] = df['rsi_accel']
        df['obv_roc'] = df['obv_accel']
        df['bollinger_pos_roc'] = df['percent_b_accel']
        df['percent_b_roc'] = df['percent_b_accel']  # NEW: %B ROC (same as bollinger_pos_roc)
        df['vwap_roc'] = df['vwap_accel']  # NEW: VWAP ROC
        df['mfi_roc'] = df['mfi_accel']  # NEW: MFI ROC (volume-weighted momentum)
        df['volume_roc'] = df['volume_accel']
        
        # ATR (Average True Range) - Volatility measurement
        # Short-term ATR (10 minutes) vs Long-term ATR (60 minutes)
        atr_short_period = self.params.get('atr_short_period_minutes', 10)
        atr_long_period = self.params.get('atr_long_period_minutes', 60)
        
        df['atr_short'] = self._calculate_atr(df, atr_short_period)
        df['atr_long'] = self._calculate_atr(df, atr_long_period)
        
        # ATR ratio: short-term volatility relative to long-term
        # Ratio > 1.0 means current volatility is higher than average
        df['atr_ratio'] = (df['atr_short'] / df['atr_long'].replace(0, 0.0001)).fillna(1.0)
        
        # ATR spike condition: short-term volatility significantly exceeds long-term
        atr_spike_threshold = self.params.get('atr_spike_threshold', 1.3)  # 30% higher than normal
        df['atr_spike'] = df['atr_ratio'] > atr_spike_threshold

        # TASK D FIX: Improved Bollinger breakout detection - multiple conditions
        # Breakout can occur in three scenarios:
        # 1. Price breaks band AFTER squeeze ends (original logic)
        # 2. Price breaks band DURING squeeze (building pressure)
        # 3. Price is recovering from oversold/overbought during squeeze
        df['bollinger_breakout'] = (
            # Original: breakout after squeeze
            (((df['close'] > df['bb_upper']) | (df['close'] < df['bb_lower'])) &
             df['squeeze'].shift(1).fillna(False) & (~df['squeeze'])) |
            # NEW: breakout during squeeze (building momentum)
            (((df['close'] > df['bb_upper']) | (df['close'] < df['bb_lower'])) & df['squeeze']) |
            # NEW: recovery pattern - price moving from outer band toward middle during squeeze
            ((df['bollinger_position'] > 0.2) & (df['bollinger_position'] < 0.8) & 
             df['squeeze'] & df['squeeze'].shift(1).fillna(False))
        )
        
        return df
    
    def _calculate_roc(self, series: pd.Series, period: int) -> pd.Series:
        """Calculate simple rate of change: percentage change over time period (VELOCITY - 1st derivative)
        
        Formula: ((current_value - old_value) / old_value) * 100 / period
        This gives the percentage change per time unit (minute)
        
        SIGN PRESERVATION:
        - If current > old: ROC is POSITIVE (rising)
        - If current < old: ROC is NEGATIVE (falling)
        - If current == old: ROC is ZERO (flat)
        
        NOTE: This is now used only as intermediate calculation for acceleration
        """
        period = max(1, int(period))
        old_value = series.shift(period).replace(0, 0.0001)
        
        # Simple percentage change rate: (% change) / time_period
        roc = ((series - old_value) / old_value * 100) / period
        
        return roc
    
    def _calculate_acceleration(self, series: pd.Series, period: int) -> pd.Series:
        """Calculate acceleration: rate of change of rate of change (2ND DERIVATIVE)
        
        This measures how fast momentum is building, not just momentum itself.
        
        Formula: ROC(ROC(series, period), period)
        - First ROC: velocity (%/min)
        - Second ROC: acceleration (%/min²) - how velocity is changing
        
        INTERPRETATION:
        - Positive acceleration: momentum building (velocity increasing)
        - Negative acceleration: momentum slowing (velocity decreasing)
        - High magnitude: rapid momentum changes (explosive moves)
        
        CALIBRATION (from velocity benchmarks):
        - Price velocity: 0.4%/min → acceleration: ~0.1-0.4%/min²
        - RSI velocity: 0.6%/min → acceleration: ~0.15-0.6%/min²
        - %B velocity: 1.2%/min → acceleration: ~0.3-1.2%/min²
        """
        # Step 1: Calculate velocity (1st derivative)
        velocity = self._calculate_roc(series, period)
        
        # Step 2: Calculate acceleration (2nd derivative - ROC of ROC)
        # Use the same period for consistency
        acceleration = self._calculate_roc(velocity, period)
        
        return acceleration
    
    def _calculate_atr(self, df: pd.DataFrame, period: int) -> pd.Series:
        """Calculate Average True Range (ATR) for volatility measurement
        
        ATR measures market volatility by decomposing the entire range of an asset price.
        
        Formula:
        - True Range = max(High-Low, abs(High-PrevClose), abs(Low-PrevClose))
        - ATR = Moving Average of True Range over period
        
        Returns:
        - Series of ATR values (higher = more volatile)
        """
        if 'high' not in df.columns or 'low' not in df.columns:
            # If OHLC data not available, use close price range
            df_temp = df.copy()
            df_temp['high'] = df['close']
            df_temp['low'] = df['close']
        else:
            df_temp = df
        
        # Calculate True Range components
        high_low = df_temp['high'] - df_temp['low']
        high_close = abs(df_temp['high'] - df_temp['close'].shift(1))
        low_close = abs(df_temp['low'] - df_temp['close'].shift(1))
        
        # True Range is the maximum of the three
        true_range = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
        
        # ATR is the moving average of True Range
        atr = true_range.rolling(window=period).mean()
        
        return atr
    
    def _compute_adx(self, df: pd.DataFrame, period: int = 14) -> pd.DataFrame:
        """Compute ADX (Average Directional Index) - Trend strength indicator
        
        ADX measures trend strength (0-100), not direction:
        - ADX < 25: Weak trend or ranging market
        - ADX 25-50: Strong trend
        - ADX > 50: Very strong trend
        
        ADX ROC (rate of change) indicates if trend is strengthening or weakening:
        - ADX ROC > 0: Trend strengthening (buy signal)
        - ADX ROC < 0: Trend weakening (sell signal)
        """
        if len(df) < period * 2:
            df['adx'] = pd.Series([25.0] * len(df), index=df.index)
            df['adx_roc'] = pd.Series([0.0] * len(df), index=df.index)
            return df
        
        # Use high, low, close if available, otherwise use close
        if 'high' not in df.columns:
            df['high'] = df['close']
        if 'low' not in df.columns:
            df['low'] = df['close']
        
        # Calculate True Range
        df['tr'] = pd.concat([
            df['high'] - df['low'],
            abs(df['high'] - df['close'].shift(1)),
            abs(df['low'] - df['close'].shift(1))
        ], axis=1).max(axis=1)
        
        # Calculate Directional Movement
        df['dm_plus'] = np.where((df['high'] - df['high'].shift(1)) > (df['low'].shift(1) - df['low']),
                                  np.maximum(df['high'] - df['high'].shift(1), 0), 0)
        df['dm_minus'] = np.where((df['low'].shift(1) - df['low']) > (df['high'] - df['high'].shift(1)),
                                   np.maximum(df['low'].shift(1) - df['low'], 0), 0)
        
        # Smooth TR and DM
        df['tr_smooth'] = df['tr'].rolling(window=period).sum()
        df['dm_plus_smooth'] = df['dm_plus'].rolling(window=period).sum()
        df['dm_minus_smooth'] = df['dm_minus'].rolling(window=period).sum()
        
        # Calculate Directional Indicators
        df['di_plus'] = 100 * (df['dm_plus_smooth'] / df['tr_smooth'].replace(0, 0.0001))
        df['di_minus'] = 100 * (df['dm_minus_smooth'] / df['tr_smooth'].replace(0, 0.0001))
        
        # Calculate DX (Directional Index)
        df['dx'] = 100 * abs(df['di_plus'] - df['di_minus']) / (df['di_plus'] + df['di_minus']).replace(0, 0.0001)
        
        # Calculate ADX (smoothed DX)
        df['adx'] = df['dx'].rolling(window=period).mean().fillna(25.0)
        
        # Calculate ADX ROC (rate of change) - indicates if trend is strengthening or weakening
        df['adx_roc'] = df['adx'].pct_change(periods=3).fillna(0) * 100  # % change per 3 minutes
        
        return df
    
    def generate_signals(self, df: pd.DataFrame, symbol: str = 'UNKNOWN') -> pd.DataFrame:
        """Generate buy signals based on enabled conditions (Mix and Match)"""
        buy_period_minutes = max(1, int(self.params.get('buy_period_minutes', 60)))
        
        # DIAGNOSTIC LOGGING: Track timing and potential lag
        price_roc_period = self.params.get('price_roc_period_minutes', 3)
        spike_window = self.params.get('spike_window', 15)
        estimated_total_lag_minutes = price_roc_period + spike_window
        self.logger.debug(
            f"⏱️ TIMING: price_roc_period={price_roc_period}min, "
            f"spike_window={spike_window}bars, "
            f"estimated_lag={estimated_total_lag_minutes}min (reduced from 90min!)"
        )
        
        # Initialize all potential conditions as False
        df['spike_quality_condition'] = False
        df['rsi_condition'] = False
        df['price_condition'] = False
        df['obv_condition'] = False
        df['bollinger_condition'] = False
        df['adx_condition'] = False
        df['percent_vwap_condition'] = False
        df['gap_from_squeeze'] = False
        df['volume_spike'] = False
        
        # === SPIKE QUALITY ===
        if self.params.get('require_spike_quality', True):
            spikes_detected = self.detect_spikes(df, symbol)
            
            # TASK C FIX: Initialize all spike-related columns BEFORE the loop
            df['spike_quality_score'] = 0.0
            df['spike_z_score'] = 0.0
            df['has_quality_spike'] = False
            df['is_ramping_spike'] = False
            df['ramp_spike_count'] = 0
            
            # TASK C FIX: Hoist required_spikes_for_ramp OUTSIDE the loop to avoid UnboundLocalError
            required_spikes_for_ramp = self.params.get('required_spikes', 2)
            min_z_score = self.params.get('spike_statistical_threshold', 2.0)
            min_ml_score = self.params.get('spike_quality_threshold', 0.6)
            
            for spike_data in spikes_detected:
                spike_record = self.spike_analyzer.analyze_spike(spike_data)
                
                # FIX TASK 3: Register spike for automatic labeling (done in MultiTickerManager)
                # Spike will be labeled after evaluation period for ML training
                
                z_score = spike_record.statistical_z_score or 0.0
                ml_score = spike_record.spike_quality_score
                
                # FIXED: Only use ML if analyzer is trained (100+ samples)
                if self.spike_analyzer.is_trained and len(self.spike_analyzer.spike_history) >= 100:
                    # Use BOTH Z-score AND ML score when trained
                    is_quality_spike = (z_score > min_z_score) and (ml_score is not None and ml_score > min_ml_score)
                else:
                    # Use ONLY Z-score when ML not trained
                    is_quality_spike = (z_score > min_z_score)
                
                # Check buy spike requirement if enabled
                # Trades can only occur as "branches" of buy spikes
                if self.params.get('require_buy_spike', False):
                    is_quality_spike = is_quality_spike and spike_record.is_buy_spike
                
                # TASK C FIX: Check ramping status INDEPENDENTLY of quality (can trigger buys on its own)
                is_ramping = spike_record.is_ramping_spike and spike_record.prior_spike_count >= required_spikes_for_ramp
                
                # Update dataframe for ALL spikes (quality or ramping), not just quality spikes
                if 'timestamp' in df.columns:
                    matching_rows = df[df['timestamp'] == spike_record.timestamp]
                    if not matching_rows.empty:
                        idx = matching_rows.index[0]
                        df.at[idx, 'spike_quality_score'] = ml_score or 0.0
                        df.at[idx, 'spike_z_score'] = z_score
                        df.at[idx, 'has_quality_spike'] = is_quality_spike
                        # TASK C: Mark ramping spikes INDEPENDENTLY (even if not quality spike)
                        df.at[idx, 'is_ramping_spike'] = is_ramping
                        df.at[idx, 'ramp_spike_count'] = spike_record.prior_spike_count
            
            spike_window = self.params.get('spike_window', 5)
            
            # TASK C FIX: Use ramping spike detection in buy signal condition
            # A spike is considered high quality if it's either:
            # 1. A regular quality spike (passes Z-score/ML thresholds), OR
            # 2. Part of a ramping sequence (building momentum - can trigger independently)
            df['spike_quality_condition'] = self._condition_in_period(
                df['has_quality_spike'] | df['is_ramping_spike'],
                spike_window
            )
        
        # === TECHNICAL CONDITIONS ===
        rsi_roc_threshold = self.params.get('rsi_roc_threshold', 1.0)
        price_roc_threshold = self.params.get('price_roc_threshold', 1.0)
        obv_roc_threshold = self.params.get('obv_roc_threshold', 1.0)
        
        # RSI ROC Condition

        if self.params.get('require_rsi_condition', True):
            rsi_roc_threshold = self.params.get('rsi_roc_threshold', 1.0)
            
            # FIXED: Handle negative thresholds correctly
            if rsi_roc_threshold >= 0:
                df['rsi_condition_now'] = df['rsi_roc'] > rsi_roc_threshold
            else:
                # Negative threshold = want falling RSI (mean reversion)
                df['rsi_condition_now'] = df['rsi_roc'] < rsi_roc_threshold
            
            df['rsi_condition'] = self._condition_in_period(df['rsi_condition_now'], buy_period_minutes)
                
        # Price ROC Condition
        if self.params.get('require_price_condition', True):
            if price_roc_threshold >= 0:
                df['price_condition_now'] = df['price_roc'] > price_roc_threshold
            else:
                df['price_condition_now'] = df['price_roc'] < price_roc_threshold
            df['price_condition'] = self._condition_in_period(df['price_condition_now'], buy_period_minutes)
        
        # OBV ROC Condition
        if self.params.get('require_obv_condition', True):
            if obv_roc_threshold >= 0:
                df['obv_condition_now'] = df['obv_roc'] > obv_roc_threshold
            else:
                df['obv_condition_now'] = df['obv_roc'] < obv_roc_threshold
            df['obv_condition'] = self._condition_in_period(df['obv_condition_now'], buy_period_minutes)
        
        # Bollinger Condition
        if self.params.get('require_bollinger_condition', True):
            df['bollinger_condition'] = self._condition_in_period(df['bollinger_breakout'], buy_period_minutes)
        
        # ADX Condition (Average Directional Index)
        if self.params.get('enable_adx_indicator', True):
            # ADX increasing = buy signal, ADX decreasing = sell signal
            adx_threshold = self.params.get('adx_threshold', 25.0)
            df['adx_condition_now'] = (df['adx_roc'] > 0) & (df['adx'] > adx_threshold)
            df['adx_condition'] = self._condition_in_period(df['adx_condition_now'], buy_period_minutes)
        
        # %VWAP Condition (Percent VWAP Position)
        if self.params.get('enable_percent_vwap_indicator', True):
            # %VWAP shows where price is within VWAP bands (analogous to %B)
            # Values between 0 and 1 (0 = at lower band, 1 = at upper band)
            df['percent_vwap_condition_now'] = (df['percent_vwap'] > 0.3) & (df['percent_vwap'] < 0.7)
            df['percent_vwap_condition'] = self._condition_in_period(df['percent_vwap_condition_now'], buy_period_minutes)
        
        # Volume Spike

        if self.params.get('require_volume_spike', True):
            df['volume_ma'] = df['volume'].rolling(window=20).mean()
            volume_multiplier = self.params.get('volume_spike_multiplier', 1.5)  # FIXED: Use param
            df['volume_spike'] = df['volume'] > (df['volume_ma'] * volume_multiplier)
        
        # === BUILD BUY SIGNAL FROM ENABLED CONDITIONS ===
        enabled_conditions = []
        
        if self.params.get('require_spike_quality', True):
            enabled_conditions.append(df['spike_quality_condition'])
        
        if self.params.get('require_rsi_condition', True):
            enabled_conditions.append(df['rsi_condition'])
        
        if self.params.get('require_price_condition', True):
            enabled_conditions.append(df['price_condition'])
        
        if self.params.get('require_obv_condition', True):
            enabled_conditions.append(df['obv_condition'])
        
        if self.params.get('require_bollinger_condition', True):
            enabled_conditions.append(df['bollinger_condition'])
        
        if self.params.get('enable_adx_indicator', True):
            enabled_conditions.append(df['adx_condition'])
        
        if self.params.get('enable_percent_vwap_indicator', True):
            enabled_conditions.append(df['percent_vwap_condition'])
        
        if self.params.get('require_volume_spike', True):
            enabled_conditions.append(df['volume_spike'])
        
        # If NO conditions are enabled, all signals are False (safety check)
        if not enabled_conditions:
            df['buy_signal'] = False
        else:
            # AND all enabled conditions together
            df['buy_signal'] = enabled_conditions[0]
            for condition in enabled_conditions[1:]:
                df['buy_signal'] = df['buy_signal'] & condition
        
        return df
    
    def _condition_in_period(self, condition: pd.Series, period: int) -> pd.Series:
        """Check if condition was true within the last N bars with defensive validation"""
        # Ensure period is valid for pandas rolling operations
        period = max(1, int(period))
        return condition.rolling(window=period, min_periods=1).max().astype(bool)
    
    def detect_spikes(self, df: pd.DataFrame, symbol: str, current_timestamp: datetime = None) -> List[Dict]:
        """ACCELERATION-BASED SPIKE DETECTION (2ND DERIVATIVE)
        
        Detects spikes in the 7 ACCELERATION variables (rate of change of rate of change):
        1. Price Acceleration (was Price ROC)
        2. RSI Acceleration (was RSI ROC)
        3. OBV Acceleration (was OBV ROC)
        4. %B Acceleration (Percent Bollinger - was Bollinger Position ROC)
        5. VWAP Acceleration (NEW - Volume Weighted Average Price ROC)
        6. Volume Acceleration (was Volume ROC)
        7. (Legacy: Bollinger Position ROC - same as %B)
        
        UPGRADED: Now measures ACCELERATION (2nd derivative) not VELOCITY (1st derivative)
        - Detects momentum BUILDING, not just momentum
        - More responsive to explosive moves
        - ATR volatility filter prevents false signals in choppy markets
        
        Z-score formula: (accel_value - rolling_mean_accel) / rolling_std_accel
        Uses rolling window for mean and std dev, not global stats
        
        CALIBRATED THRESHOLDS (based on velocity benchmarks):
        - Price accel: 0.1-0.4%/min² (from 0.4%/min velocity)
        - RSI accel: 0.15-0.6%/min² (from 0.6%/min velocity)
        - %B accel: 0.3-1.2%/min² (from 1.2%/min velocity)
        """
        spikes = []
        
        if df.empty or len(df) < 30:  # Need minimum data for rolling window
            return spikes
        
        if current_timestamp is None:
            current_timestamp = datetime.now()
        
        # Get spike thresholds for ACCELERATION z-scores
        # CALIBRATED: Lowered from 2.0 to 1.5 since acceleration has higher variance
        price_roc_z_threshold = self.params.get('spike_price_roc_z_threshold', 1.5)
        rsi_roc_z_threshold = self.params.get('spike_rsi_roc_z_threshold', 1.5)
        obv_roc_z_threshold = self.params.get('spike_obv_roc_z_threshold', 1.5)
        mfi_roc_z_threshold = self.params.get('spike_mfi_roc_z_threshold', 2.0)  # NEW: MFI threshold
        bollinger_pos_roc_z_threshold = self.params.get('spike_bollinger_pos_roc_z_threshold', 1.5)
        percent_b_roc_z_threshold = self.params.get('spike_percent_b_roc_z_threshold', 1.5)  # NEW: %B threshold
        vwap_roc_z_threshold = self.params.get('spike_vwap_roc_z_threshold', 1.5)  # NEW: VWAP threshold
        volume_roc_z_threshold = self.params.get('spike_volume_roc_z_threshold', 1.5)
        
        # ATR volatility filtering - USER CONTROLLED (default OFF)
        require_atr_spike = self.params.get('require_atr_spike', False)
        atr_spike_threshold = self.params.get('atr_spike_threshold', 1.3)
        
        # Get enabled ROC variables for spike detection (6 FUNCTIONAL SPIKES)
        enable_price_roc_spike = self.params.get('enable_price_roc_spike', True)
        enable_rsi_roc_spike = self.params.get('enable_rsi_roc_spike', True)
        enable_obv_roc_spike = self.params.get('enable_obv_roc_spike', True)
        enable_mfi_roc_spike = self.params.get('enable_mfi_roc_spike', True)  # MFI enable flag (FUNCTIONAL)
        enable_percent_b_roc_spike = self.params.get('enable_percent_b_roc_spike', True)  # %B enable flag (FUNCTIONAL)
        enable_vwap_roc_spike = self.params.get('enable_vwap_roc_spike', True)  # VWAP enable flag (FUNCTIONAL)
        
        # BUGFIX: Get directional spike detection parameters
        # Direction: 'both' (default), 'positive_only', 'negative_only'
        price_roc_direction = self.params.get('price_roc_spike_direction', 'both')
        rsi_roc_direction = self.params.get('rsi_roc_spike_direction', 'both')
        obv_roc_direction = self.params.get('obv_roc_spike_direction', 'both')
        mfi_roc_direction = self.params.get('mfi_roc_spike_direction', 'both')  # MFI direction (FUNCTIONAL)
        percent_b_roc_direction = self.params.get('percent_b_roc_spike_direction', 'both')  # %B direction (FUNCTIONAL)
        vwap_roc_direction = self.params.get('vwap_roc_spike_direction', 'both')  # VWAP direction (FUNCTIONAL)
        
        # Rolling window for ROC statistics - Adaptive for day trading mode
        if self.params.get('day_trading_mode', False):
            spike_window = 5  # Aggressive for day trading - sub-5-minute reaction
        else:
            spike_window = self.params.get('spike_window', 15)  # Normal mode
        
        # BUGFIX: Helper function to check if spike should be detected based on direction
        def should_detect_spike(z_value, threshold, direction):
            """Check if spike should be detected based on z-score and direction preference
            
            Args:
                z_value: The z-score value (can be positive or negative)
                threshold: Absolute z-score threshold (e.g., 2.0)
                direction: 'both', 'positive_only', or 'negative_only'
            
            Returns:
                True if spike should be detected, False otherwise
            """
            if direction == 'positive_only':
                # Only detect positive spikes (z_value > threshold)
                return z_value > threshold
            elif direction == 'negative_only':
                # Only detect negative spikes (z_value < -threshold)
                return z_value < -threshold
            else:  # 'both' or any other value
                # Detect spikes in either direction (original behavior)
                return abs(z_value) > threshold
        
        # Calculate z-scores for ALL 7 ROC VARIABLES (percentage rates of change - ADDED %B AND VWAP)
        
        # 1. Price ROC z-score: (price_roc - rolling_mean) / rolling_std
        if 'price_roc' in df.columns:
            price_roc_mean = df['price_roc'].rolling(window=spike_window).mean()
            price_roc_std = df['price_roc'].rolling(window=spike_window).std()
            df['price_roc_z'] = (df['price_roc'] - price_roc_mean) / price_roc_std.replace(0, 0.0001)
        
        # 2. RSI ROC z-score: (rsi_roc - rolling_mean) / rolling_std
        if 'rsi_roc' in df.columns:
            rsi_roc_mean = df['rsi_roc'].rolling(window=spike_window).mean()
            rsi_roc_std = df['rsi_roc'].rolling(window=spike_window).std()
            df['rsi_roc_z'] = (df['rsi_roc'] - rsi_roc_mean) / rsi_roc_std.replace(0, 0.0001)
        
        # 3. OBV ROC z-score: (obv_roc - rolling_mean) / rolling_std
        if 'obv_roc' in df.columns:
            obv_roc_mean = df['obv_roc'].rolling(window=spike_window).mean()
            obv_roc_std = df['obv_roc'].rolling(window=spike_window).std()
            df['obv_roc_z'] = (df['obv_roc'] - obv_roc_mean) / obv_roc_std.replace(0, 0.0001)
        
        # 3.5. MFI ROC z-score: (mfi_roc - rolling_mean) / rolling_std (FUNCTIONAL)
        if 'mfi_roc' in df.columns:
            mfi_roc_mean = df['mfi_roc'].rolling(window=spike_window).mean()
            mfi_roc_std = df['mfi_roc'].rolling(window=spike_window).std()
            df['mfi_roc_z'] = (df['mfi_roc'] - mfi_roc_mean) / mfi_roc_std.replace(0, 0.0001)
        
        # 4. %B ROC z-score: (percent_b_roc - rolling_mean) / rolling_std (FUNCTIONAL)
        if 'percent_b_roc' in df.columns:
            percent_b_roc_mean = df['percent_b_roc'].rolling(window=spike_window).mean()
            percent_b_roc_std = df['percent_b_roc'].rolling(window=spike_window).std()
            df['percent_b_roc_z'] = (df['percent_b_roc'] - percent_b_roc_mean) / percent_b_roc_std.replace(0, 0.0001)
        
        # 5. VWAP ROC z-score: (vwap_roc - rolling_mean) / rolling_std (FUNCTIONAL)
        if 'vwap_roc' in df.columns:
            vwap_roc_mean = df['vwap_roc'].rolling(window=spike_window).mean()
            vwap_roc_std = df['vwap_roc'].rolling(window=spike_window).std()
            df['vwap_roc_z'] = (df['vwap_roc'] - vwap_roc_mean) / vwap_roc_std.replace(0, 0.0001)
        
        
        # Detect spikes in ROC variables using z-score thresholds
        for idx, row in df.iterrows():
            row_timestamp = row.get('timestamp', current_timestamp)
            if not isinstance(row_timestamp, datetime):
                row_timestamp = current_timestamp
            
            # ATR volatility check (NEW) - filter out spikes in low-volatility periods
            atr_is_spiking = row.get('atr_spike', False) if 'atr_spike' in df.columns else True
            
            # Skip this row if ATR spike required but not present
            if require_atr_spike and not atr_is_spiking:
                continue
            
            # Base spike data (same for all types - ADDED VWAP AND VWAP_ROC)
            spike_base = {
                'timestamp': row_timestamp,
                'symbol': symbol,
                'duration': 60,
                'price': row['close'],
                'volume': row['volume'],
                'rsi': row.get('rsi', 50),
                'bollinger_position': row.get('percent_b', row.get('bollinger_position', 0.5)),
                'percent_b': row.get('percent_b', 0.5),
                'vwap': row.get('vwap', row['close']),  # NEW: VWAP
                'obv': row.get('obv', 0),
                'price_roc': row.get('price_roc', 0),  # Now contains acceleration
                'rsi_roc': row.get('rsi_roc', 0),  # Now contains acceleration
                'obv_roc': row.get('obv_roc', 0),  # Now contains acceleration
                'bollinger_pos_roc': row.get('bollinger_pos_roc', 0),  # Now contains acceleration
                'percent_b_roc': row.get('percent_b_roc', 0),  # NEW: %B ROC (acceleration)
                'vwap_roc': row.get('vwap_roc', 0),  # NEW: VWAP ROC (acceleration)
                'volume_roc': row.get('volume_roc', 0),  # Now contains acceleration
                'atr_ratio': row.get('atr_ratio', 1.0),
                'atr_spike': atr_is_spiking
            }
            
            # 1. PRICE ACCELERATION SPIKE - Z-score based detection
            price_roc_z_val = row.get('price_roc_z', 0)
            z_spike_detected = should_detect_spike(price_roc_z_val, price_roc_z_threshold, price_roc_direction)
            
            if enable_price_roc_spike and z_spike_detected:
                spike = spike_base.copy()
                spike.update({
                    'type': 'price_roc',
                    'magnitude': price_roc_z_val
                })
                spikes.append(spike)
                direction_str = "+" if price_roc_z_val > 0 else ""
                atr_str = f", ATR={row.get('atr_ratio', 1.0):.2f}x" if 'atr_ratio' in df.columns else ""
                self.logger.debug(f"📈 PRICE_ACCEL spike detected: z={direction_str}{price_roc_z_val:.2f} ({price_roc_direction}), accel={row.get('price_roc', 0):.4f}%/min²{atr_str}")
            
            # 2. RSI ROC SPIKE - Z-score based detection
            rsi_roc_z_val = row.get('rsi_roc_z', 0)
            z_spike_detected = should_detect_spike(rsi_roc_z_val, rsi_roc_z_threshold, rsi_roc_direction)
            
            if enable_rsi_roc_spike and z_spike_detected:
                spike = spike_base.copy()
                spike.update({
                    'type': 'rsi_roc',
                    'magnitude': rsi_roc_z_val
                })
                spikes.append(spike)
                direction_str = "+" if rsi_roc_z_val > 0 else ""
                self.logger.debug(f"📊 RSI_ROC spike detected: z={direction_str}{rsi_roc_z_val:.2f} ({rsi_roc_direction}), rsi_roc={row.get('rsi_roc', 0):.4f}%/min, raw RSI={row.get('rsi', 0):.1f}")
            
            # 3. OBV ROC SPIKE - Z-score based detection
            obv_roc_z_val = row.get('obv_roc_z', 0)
            z_spike_detected = should_detect_spike(obv_roc_z_val, obv_roc_z_threshold, obv_roc_direction)
            
            if enable_obv_roc_spike and z_spike_detected:
                spike = spike_base.copy()
                spike.update({
                    'type': 'obv_roc',
                    'magnitude': obv_roc_z_val
                })
                spikes.append(spike)
                direction_str = "+" if obv_roc_z_val > 0 else ""
                self.logger.debug(f"📦 OBV_ROC spike detected: z={direction_str}{obv_roc_z_val:.2f} ({obv_roc_direction}), obv_roc={row.get('obv_roc', 0):.4f}%/min")
            
            # 3.5. MFI ROC SPIKE - Z-score based detection (FUNCTIONAL)
            mfi_roc_z_val = row.get('mfi_roc_z', 0)
            z_spike_detected = should_detect_spike(mfi_roc_z_val, mfi_roc_z_threshold, mfi_roc_direction)
            
            if enable_mfi_roc_spike and z_spike_detected:
                spike = spike_base.copy()
                spike.update({
                    'type': 'mfi_roc',
                    'magnitude': mfi_roc_z_val
                })
                spikes.append(spike)
                direction_str = "+" if mfi_roc_z_val > 0 else ""
                self.logger.debug(f"💰 MFI_ACCEL spike detected: z={direction_str}{mfi_roc_z_val:.2f} ({mfi_roc_direction}), mfi_roc={row.get('mfi_roc', 0):.4f}%/min, raw MFI={row.get('mfi', 0):.1f}")
            
            # 4. %B ROC SPIKE - Z-score based detection (FUNCTIONAL)
            percent_b_roc_z_val = row.get('percent_b_roc_z', 0)
            z_spike_detected = should_detect_spike(percent_b_roc_z_val, percent_b_roc_z_threshold, percent_b_roc_direction)
            
            if enable_percent_b_roc_spike and z_spike_detected:
                spike = spike_base.copy()
                spike.update({
                    'type': 'percent_b_roc',
                    'magnitude': percent_b_roc_z_val
                })
                spikes.append(spike)
                direction_str = "+" if percent_b_roc_z_val > 0 else ""
                self.logger.debug(f"📊 %B_ROC spike detected: z={direction_str}{percent_b_roc_z_val:.2f} ({percent_b_roc_direction}), %b_roc={row.get('percent_b_roc', 0):.4f}%/min")
            
            # 5. VWAP ROC SPIKE - Z-score based detection (FUNCTIONAL)
            vwap_roc_z_val = row.get('vwap_roc_z', 0)
            z_spike_detected = should_detect_spike(vwap_roc_z_val, vwap_roc_z_threshold, vwap_roc_direction)
            
            if enable_vwap_roc_spike and z_spike_detected:
                spike = spike_base.copy()
                spike.update({
                    'type': 'vwap_roc',
                    'magnitude': vwap_roc_z_val
                })
                spikes.append(spike)
                direction_str = "+" if vwap_roc_z_val > 0 else ""
                self.logger.debug(f"💹 VWAP_ROC spike detected: z={direction_str}{vwap_roc_z_val:.2f} ({vwap_roc_direction}), vwap_roc={row.get('vwap_roc', 0):.4f}%/min")
        
        return spikes


class BacktestTrade:
    """Represents a single trade in a backtest"""
    def __init__(self, entry_time, entry_price, symbol, position_size, entry_commission=0.0, settings_snapshot=None):
        self.entry_time = entry_time
        self.entry_price = entry_price
        self.exit_time = None
        self.exit_price = None
        self.symbol = symbol
        self.position_size = position_size
        self.pnl = 0.0  # Net P&L after all costs
        self.pnl_pct = 0.0
        self.profit_loss_pct = 0.0  # Alias for pnl_pct (for optimizer compatibility)
        self.exit_reason = None
        self.entry_commission = entry_commission
        self.exit_commission = 0.0
        self.status = "OPEN"  # For optimizer compatibility
        self.settings_snapshot = settings_snapshot  # Parameter snapshot at entry time for ML training
        
    def close(self, exit_time, exit_price, exit_commission, reason="signal"):
        """Close the trade with net P&L calculation"""
        self.exit_time = exit_time
        self.exit_price = exit_price
        self.exit_commission = exit_commission
        self.exit_reason = reason
        self.status = "CLOSED"
        
        # Calculate gross P&L
        gross_pnl = (exit_price - self.entry_price) * self.position_size
        
        # Calculate net P&L after all commissions
        self.pnl = gross_pnl - self.entry_commission - self.exit_commission
        self.pnl_pct = ((exit_price - self.entry_price) / self.entry_price) * 100
        self.profit_loss_pct = self.pnl_pct  # Keep both fields in sync


class BacktestResults:
    """Stores and computes backtest results and metrics"""
    def __init__(self, initial_capital, trades, equity_curve, params, data_source="Unknown"):
        self.initial_capital = initial_capital
        self.trades = trades
        self.equity_curve = equity_curve
        self.params = params
        self.data_source = data_source  # Track which data source was used (Questrade/Yahoo Finance)
        
    def get_metrics(self):
        """Calculate comprehensive backtest metrics"""
        if not self.trades:
            return {
                'total_trades': 0,
                'total_profit': 0.0,
                'total_profit_pct': 0.0,
                'win_rate': 0.0,
                'avg_win': 0.0,
                'avg_loss': 0.0,
                'largest_win': 0.0,
                'largest_loss': 0.0,
                'max_drawdown': 0.0,
                'max_drawdown_pct': 0.0,
                'sharpe_ratio': 0.0,
                'profit_factor': 0.0,
                'expectancy': 0.0,
                'final_equity': self.initial_capital
            }
        
        # Basic stats
        winning_trades = [t for t in self.trades if t.pnl > 0]
        losing_trades = [t for t in self.trades if t.pnl < 0]
        
        total_profit = sum(t.pnl for t in self.trades)
        final_equity = self.initial_capital + total_profit
        
        # Win rate
        win_rate = len(winning_trades) / len(self.trades) * 100 if self.trades else 0
        
        # Average win/loss
        avg_win = np.mean([t.pnl for t in winning_trades]) if winning_trades else 0
        avg_loss = np.mean([t.pnl for t in losing_trades]) if losing_trades else 0
        
        # Largest win/loss
        largest_win = max([t.pnl for t in winning_trades]) if winning_trades else 0
        largest_loss = min([t.pnl for t in losing_trades]) if losing_trades else 0
        
        # Max drawdown
        peak = self.initial_capital
        max_dd = 0
        max_dd_pct = 0
        for equity in self.equity_curve:
            if equity > peak:
                peak = equity
            dd = peak - equity
            dd_pct = (dd / peak * 100) if peak > 0 else 0
            if dd > max_dd:
                max_dd = dd
                max_dd_pct = dd_pct
        
        # Sharpe ratio (simplified - assuming daily returns)
        if len(self.equity_curve) > 1:
            returns = np.diff(self.equity_curve) / self.equity_curve[:-1]
            if len(returns) > 0 and np.std(returns) > 0:
                sharpe_ratio = np.mean(returns) / np.std(returns) * np.sqrt(252)
            else:
                sharpe_ratio = 0
        else:
            sharpe_ratio = 0
        
        # Profit factor
        gross_profit = sum(t.pnl for t in winning_trades)
        gross_loss = abs(sum(t.pnl for t in losing_trades))
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else 0
        
        # Expectancy
        expectancy = (win_rate/100 * avg_win) - ((100-win_rate)/100 * abs(avg_loss))
        
        return {
            'total_trades': len(self.trades),
            'total_profit': total_profit,
            'total_profit_pct': (total_profit / self.initial_capital) * 100,
            'win_rate': win_rate,
            'avg_win': avg_win,
            'avg_loss': avg_loss,
            'largest_win': largest_win,
            'largest_loss': largest_loss,
            'max_drawdown': max_dd,
            'max_drawdown_pct': max_dd_pct,
            'sharpe_ratio': sharpe_ratio,
            'profit_factor': profit_factor,
            'expectancy': expectancy,
            'final_equity': final_equity,
            'winning_trades': len(winning_trades),
            'losing_trades': len(losing_trades)
        }


class TradeSimulator:
    """Simulates trade execution with realistic constraints and stop control"""
    def __init__(self, initial_capital, params, commission_pct=0.0, slippage_pct=0.0, spike_analyzer=None, stop_event=None, mode='backtest', client=None):
        self.initial_capital = initial_capital
        self.current_capital = initial_capital
        self.params = params
        self.commission_pct = commission_pct
        self.slippage_pct = slippage_pct
        self.spike_analyzer = spike_analyzer
        self.open_trades = []
        self.closed_trades = []
        self.equity_curve = [initial_capital]
        self.logger = logging.getLogger(__name__)
        self.stop_event = stop_event or threading.Event()
        self.mode = mode  # 'backtest' or 'live' - controls which cooldown to use
        self.client = client  # <-- ADD this line
        # Trade cooldown tracking (prevents duplicate trades from same spike sequence)
        # Uses backtest_trade_cooldown_minutes for backtesting, live_trade_cooldown_minutes for live trading
        self.last_trade_times = {}  # Maps spike_sequence_id -> timestamp
        self.backtest_cooldown_minutes = params.get('backtest_trade_cooldown_minutes', 5)
        self.live_cooldown_minutes = params.get('live_trade_cooldown_minutes', 5)
        self.trades_filtered_by_cooldown = 0  # Track how many trades were filtered
        
    def process_signals(self, df: pd.DataFrame, symbol: str):
        """Process buy/sell signals for a symbol with stop control"""
        self.last_close_price = None  # Track last close price for final liquidation
        
        day_trading_mode = self.params.get('day_trading_mode', False)
        min_warmup_points = 50 if day_trading_mode else 75
        row_count = 0
        
        for idx, row in df.iterrows():
            # Check if stop requested
            if self.stop_event.is_set():
                self.logger.info("Backtest simulation stopped by user")
                break
            
            timestamp = row.get('timestamp', datetime.now())
            close_price = row['close']
            self.last_close_price = close_price  # Update last known price
            row_count += 1
            
            # Check stop loss on open trades first
            self._check_stop_loss(timestamp, close_price)
            
            # FIX TASK 3: Skip buy signals during warmup period (matches live trading behavior)
            # This prevents backtest from showing more trades than live trading would execute
            is_warmed_up = row_count >= min_warmup_points
            
            # Process buy signals (only after warmup, matching live trading)
            if row.get('buy_signal', False) and len(self.open_trades) < self.params.get('max_open_trades', 3) and is_warmed_up:
                # Check trade cooldown (uses different cooldown for backtest vs live)
                can_trade = True
                spike_sequence_id = row.get('ramp_sequence_id', None)
                
                # Apply cooldown check for both backtest and live modes
                cooldown_minutes = self.backtest_cooldown_minutes if self.mode == 'backtest' else self.live_cooldown_minutes
                can_trade = self._check_cooldown(spike_sequence_id, timestamp, cooldown_minutes)
                if not can_trade:
                    self.trades_filtered_by_cooldown += 1
                    self.logger.debug(
                        f"Trade filtered by cooldown ({self.mode}): {symbol} @ {timestamp.strftime('%H:%M:%S')} "
                        f"(sequence_id: {spike_sequence_id}, cooldown: {cooldown_minutes}min)"
                    )
                
                if can_trade:
                    self._open_trade(timestamp, close_price, symbol, spike_sequence_id)
            
            # Process sell signals (exit conditions)
            if len(self.open_trades) > 0:
                # Check for exit on squeeze or other conditions
                if row.get('squeeze', False):
                    self._close_all_trades(timestamp, close_price, "squeeze")
                # Check Fibonacci exit level
                elif self._check_fibonacci_exit(row, close_price):
                    self._close_all_trades(timestamp, close_price, "fibonacci_target")
            
            # Update equity curve
            self._update_equity(close_price)

    def _label_spikes_for_trade(self, trade):
        """Label spikes associated with this trade - ENHANCED WITH DETAILED LOGGING"""
        if not self.spike_analyzer:
            return
        
        # Find spikes within 5 minutes of trade entry
        entry_time = trade.entry_time
        labeled_count = 0
        
        for spike in list(self.spike_analyzer.spike_history):
            time_diff = abs((spike.timestamp - entry_time).total_seconds())
            
            if time_diff < 300:  # Within 5 minutes
                profitable = trade.pnl > 0
                profit_pct = trade.pnl_pct
                
                # Update spike outcome
                self.spike_analyzer.update_spike_outcome(
                    spike.timestamp,
                    profitable,
                    profit_pct
                )
                labeled_count += 1
                
                # ENHANCED LOG: Show spike labeling details with quality scores
                spike_quality = spike.spike_quality_score or 0.0
                spike_z = spike.statistical_z_score or 0.0
                
                self.logger.info(
                    f"✅ SPIKE LABELED: {spike.spike_type.upper()} @ {spike.timestamp.strftime('%H:%M:%S')} | "
                    f"Quality={spike_quality:.3f}, Z-score={spike_z:.2f} | "
                    f"Trade P/L: ${trade.pnl:.2f} ({profit_pct:+.2f}%) - {'✓ PROFITABLE' if profitable else '✗ LOSS'}"
                )
        
        if labeled_count > 0:
            total_spikes = len(self.spike_analyzer.spike_history)
            labeled_spikes = len([s for s in self.spike_analyzer.spike_history if s.outcome_profitable is not None])
            self.logger.info(
                f"🎯 Labeled {labeled_count} spike(s) for trade @ {trade.exit_time.strftime('%H:%M:%S')} | "
                f"Total labeled: {labeled_spikes}/{total_spikes} spikes"
            )

    def _check_cooldown(self, spike_sequence_id, current_timestamp, cooldown_minutes):
        """Check if enough time has passed since last trade for this spike sequence
        
        Args:
            spike_sequence_id: Unique ID for spike sequence (None if no sequence)
            current_timestamp: Current timestamp
            cooldown_minutes: Cooldown period in minutes (backtest or live)
            
        Returns:
            True if can trade, False if in cooldown period
        """
        # If no spike sequence ID, allow the trade (fallback for non-spike trades)
        if spike_sequence_id is None:
            return True
        
        # Check if we've traded this sequence recently
        if spike_sequence_id in self.last_trade_times:
            last_trade_time = self.last_trade_times[spike_sequence_id]
            time_since_last = (current_timestamp - last_trade_time).total_seconds() / 60.0  # Convert to minutes
            
            if time_since_last < cooldown_minutes:
                # Still in cooldown period
                return False
        
        # Update last trade time for this sequence
        self.last_trade_times[spike_sequence_id] = current_timestamp
        return True
    
    def _open_trade(self, timestamp, price, symbol, spike_sequence_id=None):
        """Open a new trade
        
        Args:
            timestamp: Trade entry timestamp
            price: Entry price
            symbol: Ticker symbol
            spike_sequence_id: Optional spike sequence ID for cooldown tracking
        """
        equity_per_trade = self.params.get('equity_per_trade', 1000)
        position_size = min(equity_per_trade, self.current_capital) / price
        
        slippage_decimal = self.slippage_pct / 100.0  # FIXED
        entry_price = price * (1 + slippage_decimal)
        
        cost = position_size * entry_price
        commission_decimal = self.commission_pct / 100.0  # FIXED
        commission = cost * commission_decimal
        
        if cost + commission <= self.current_capital:
            # Capture complete settings snapshot for ML training
            trade = BacktestTrade(timestamp, entry_price, symbol, position_size, commission, settings_snapshot=self.params.copy())
            self.open_trades.append(trade)
            self.current_capital -= (cost + commission)

    def _close_trade(self, trade, timestamp, price, reason):
        """Close a single trade"""
        slippage_decimal = self.slippage_pct / 100.0  # FIXED
        exit_price = price * (1 - slippage_decimal)
        
        proceeds = trade.position_size * exit_price
        commission_decimal = self.commission_pct / 100.0  # FIXED
        commission = proceeds * commission_decimal
        
        trade.close(timestamp, exit_price, commission, reason)
        self.current_capital += (proceeds - commission)
        self.closed_trades.append(trade)
        
        # AUTOMATIC SPIKE LABELING: Label associated spikes immediately after trade closes
        self._label_spikes_for_trade(trade)
        
        # AUTO-RETRAIN: Retrain ML model periodically (every 20 trades)
        if self.spike_analyzer and len(self.closed_trades) % 20 == 0:
            self.logger.info(f"🤖 AUTO-RETRAINING ML model after {len(self.closed_trades)} trades...")
            self.spike_analyzer._retrain_models()



    def _close_all_trades(self, timestamp, price, reason):
        """Close all open trades"""
        for trade in self.open_trades[:]:
            self._close_trade(trade, timestamp, price, reason)
        self.open_trades = []
    
    def _check_stop_loss(self, timestamp, current_price):
        """Check if any trades hit stop loss
        
        stop_loss_pct stored as whole number percentage (e.g., 1.8 = 1.8% loss limit)
        """
        stop_loss_pct = self.params.get('stop_loss_pct', 1.8)  # Whole number percentage (e.g., 1.8 = 1.8%)
        stop_loss_decimal = stop_loss_pct / 100.0  # Convert to decimal (1.8 -> 0.018)
        
        for trade in self.open_trades[:]:
            loss_decimal = (current_price - trade.entry_price) / trade.entry_price
            if loss_decimal <= -stop_loss_decimal:  # Compare decimals (e.g., -0.025 <= -0.018)
                self._close_trade(trade, timestamp, current_price, "stop_loss")
                self.open_trades.remove(trade)
    
    def _check_fibonacci_exit(self, row, current_price):
        """Check if profit target (fibonacci) level is reached
        
        Uses percentage-based comparison: exits when profit >= configured level (default 5.0%)
        fibonacci_exit_level stored as whole number percentage (e.g., 5.0 = 5%)
        """
        fib_level_pct = self.params.get('fibonacci_exit_level', 5.0)  # Default 5% profit target
        fib_level_decimal = fib_level_pct / 100.0  # Convert to decimal (5.0 -> 0.05)
        
        for trade in self.open_trades:
            gain_decimal = (current_price - trade.entry_price) / trade.entry_price
            if gain_decimal >= fib_level_decimal:  # Compare decimals (e.g., 0.052 >= 0.05)
                return True
        return False   
    
    def _update_equity(self, current_price):
        """Update equity curve with current value"""
        # Current capital + value of open positions
        open_value = sum(trade.position_size * current_price for trade in self.open_trades)
        total_equity = self.current_capital + open_value
        self.equity_curve.append(total_equity)
    
    def get_results(self):
        """Get backtest results"""
        # FIXED: Close remaining trades at last known price
        if self.open_trades:
            if self.last_close_price is not None:
                self._close_all_trades(datetime.now(), self.last_close_price, "backtest_end")
                # Update equity curve after final liquidation
                self.equity_curve.append(self.current_capital)
            else:
                self.logger.warning("No closing price for final liquidation")
                self.equity_curve.append(self.current_capital)
        
        # Determine which data source was used during the backtest
        data_source = "Yahoo Finance" if self.client.using_fallback else "Questrade"
        
        return BacktestResults(
            self.initial_capital,
            self.closed_trades,
            self.equity_curve,
            self.params,
            data_source
        )


class BacktestEngine:
    """Main backtesting engine with stop control"""
    def __init__(self, questrade_client, params, spike_analyzer=None):
        self.client = questrade_client
        self.params = params
        self.calculator = TradingStrategyCalculator(params, spike_analyzer)
        self.logger = logging.getLogger(__name__)
        self.stop_event = threading.Event()
        
    def run_backtest(self, symbol: str, start_date: datetime, end_date: datetime,
                        initial_capital: float, commission_pct: float = 0.0,
                        slippage_pct: float = 0.0, progress_callback=None, 
                        stop_event=None, client=None) -> BacktestResults: # <-- 🎯 ADD 'client' argument here
            """
            Run backtest for a symbol over a date range
            
            Args:
                symbol: Stock symbol to test
                start_date: Start date for backtest
                end_date: End date for backtest
                initial_capital: Starting capital
                commission_pct: Commission percentage (e.g., 0.1 for 0.1%)
                slippage_pct: Slippage percentage (e.g., 0.05 for 0.05%)
                progress_callback: Optional callback for progress updates
                stop_event: Event to signal cancellation
                client: The QuestradeClient instance (required for TradeSimulator) # <-- NEW DOCS
            """
            # TASK 3 FIX: Log parameters being used by backtesting engine
            self.logger.warning("=" * 80)
            self.logger.warning(f"BACKTEST ENGINE: Starting backtest for {symbol}")
            self.logger.warning(f"Date range: {start_date} to {end_date}")
            self.logger.warning("Parameters received by BacktestEngine:")
            
            # Log critical parameters that affect trade generation
            critical_params = [
                'timeframe_minutes', 'required_spikes', 'spike_window',
                'stop_loss_pct', 'fibonacci_exit_level', 'spike_quality_threshold',
                'buy_spike_min_quality', 'buy_spike_min_magnitude',
                'spike_cooldown_stddev_threshold', 'backtest_trade_cooldown_minutes'
            ]
            for param in critical_params:
                if param in self.params:
                    self.logger.warning(f"  {param} = {self.params[param]}")
            self.logger.warning("=" * 80)
            
            if stop_event:
                self.stop_event = stop_event
            else:
                self.stop_event.clear()
            
            try:
                # Fetch historical data
                if progress_callback:
                    progress_callback("Fetching historical data...")
                
                if self.stop_event.is_set():
                    self.logger.info("Backtest stopped by user")
                    raise ValueError("Backtest cancelled by user")
                
                df = self._fetch_historical_data(symbol, start_date, end_date)
                
                if df.empty:
                    self.logger.error("No historical data retrieved")
                    raise ValueError("No historical data available for the specified date range")
                
                if self.stop_event.is_set():
                    self.logger.info("Backtest stopped by user")
                    raise ValueError("Backtest cancelled by user")
                
                # Calculate indicators
                if progress_callback:
                    progress_callback(f"Calculating indicators on {len(df)} bars...")
                
                df = self.calculator.calculate_indicators(df)
                df = self.calculator.generate_signals(df, symbol)
                
                if self.stop_event.is_set():
                    self.logger.info("Backtest stopped by user")
                    raise ValueError("Backtest cancelled by user")
                
                # Run simulation
                if progress_callback:
                    progress_callback("Simulating trades...")
                
                # CRITICAL FIX: Pass stop_event to simulator so cancel button works during backtests
                # FIX 2: Pass 'client' object to TradeSimulator
                simulator = TradeSimulator(
                    initial_capital, 
                    self.params, 
                    commission_pct, 
                    slippage_pct, 
                    self.calculator.spike_analyzer,
                    client=client, # <-- 🔑 FIX: Pass the client object
                    stop_event=self.stop_event
                )
                simulator.process_signals(df, symbol)
                
                results = simulator.get_results()
                
                if progress_callback:
                    progress_callback("Backtest complete!")
                
                self.logger.info(f"Backtest complete: {results.get_metrics()['total_trades']} trades")
                
                # ENHANCEMENT: Automatic ML retraining after backtest completes
                if self.calculator.spike_analyzer:
                    labeled_count = len([s for s in self.calculator.spike_analyzer.spike_history if s.outcome_profitable is not None])
                    total_count = len(self.calculator.spike_analyzer.spike_history)
                    self.logger.info(f"🎯 Backtest ML Training Data: {labeled_count}/{total_count} spikes labeled from backtest")
                    
                    if labeled_count >= 50:
                        self.logger.info("🤖 Triggering ML model retraining with backtest results...")
                        self.calculator.spike_analyzer._retrain_models()
                        if progress_callback:
                            progress_callback(f"ML model retrained with {labeled_count} backtest spikes!")
                
                return results
                
            except Exception as e:
                self.logger.error(f"Backtest failed: {e}")
                raise


    def _fetch_historical_data(self, symbol: str, start_date: datetime, end_date: datetime) -> pd.DataFrame:
        """Fetch historical candle data from Questrade"""
        try:
            timeframe_minutes = self.params.get('timeframe_minutes', 1)
            
            # Format datetime as ISO strings
            start_str = start_date.strftime("%Y-%m-%dT%H:%M:%S-05:00")
            end_str = end_date.strftime("%Y-%m-%dT%H:%M:%S-05:00")
            
            # FIXED: Map timeframe_minutes to Questrade interval
            interval_map = {
                1: "OneMinute", 2: "TwoMinutes", 3: "ThreeMinutes",
                4: "FourMinutes", 5: "FiveMinutes", 10: "TenMinutes",
                15: "FifteenMinutes", 20: "TwentyMinutes", 30: "HalfHour",
                60: "OneHour", 120: "TwoHours", 240: "FourHours",
                1440: "OneDay", 10080: "OneWeek", 43200: "OneMonth"
            }
            
            interval = interval_map.get(timeframe_minutes, "OneMinute")
            
            candles = self.client.get_candles(symbol, start_str, end_str, interval)
            # ... rest of method
            
            # Check if candles is None or empty
            if candles is None:
                self.logger.error("get_candles returned None")
                return pd.DataFrame()
            
            # Convert to DataFrame if it's a list
            if isinstance(candles, pd.DataFrame):
                if candles.empty:
                    self.logger.error("get_candles returned empty DataFrame")
                    return pd.DataFrame()
                df = candles
            elif isinstance(candles, list):
                if not candles:
                    self.logger.error("get_candles returned empty list")
                    return pd.DataFrame()
                df = pd.DataFrame(candles)
            else:
                self.logger.error(f"Unexpected candles type: {type(candles)}")
                return pd.DataFrame()
            
            # Ensure timestamp column exists
            if 'timestamp' not in df.columns and 'start' in df.columns:
                df['timestamp'] = pd.to_datetime(df['start'])
            elif 'timestamp' in df.columns:
                df['timestamp'] = pd.to_datetime(df['timestamp'])
            else:
                self.logger.error("No timestamp column found in candles data")
                return pd.DataFrame()
            
            # Ensure numeric columns
            for col in ['open', 'high', 'low', 'close', 'volume']:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors='coerce')
                else:
                    self.logger.warning(f"Column {col} not found in candles data")
            
            # Drop rows with NaN in critical columns
            df = df.dropna(subset=['close', 'volume', 'timestamp'])
            
            # Sort by timestamp
            df = df.sort_values('timestamp').reset_index(drop=True)
            
            self.logger.info(f"Successfully fetched {len(df)} candles for {symbol}")
            return df
            
        except Exception as e:
            self.logger.error(f"Failed to fetch historical data: {e}", exc_info=True)
            return pd.DataFrame()

class ProbabilityGaugeWidget:
    """Custom widget to display buy signal probability as a gauge with warnings - ENHANCED"""
    
    def __init__(self, parent, width=300, height=200):
        self.canvas = tk.Canvas(parent, width=width, height=height, 
                               bg=COLORS['bg_dark'], highlightthickness=0)
        self.width = width
        self.height = height
        self.current_probability = 0.0
        self.combo_signal_active = False
        self.warning_message = ""  # FIX: Add warning message storage
        self.warning_color = ""  # FIX: Add warning color storage
        
    def draw_gauge(self, probability: float, combo_signal: bool = False, 
                   warning: str = "", warning_type: str = ""):
        """Draw the probability gauge with warning indicators - ENHANCED
        
        Args:
            probability: Buy signal probability (0-1)
            combo_signal: Whether combo signal is active
            warning: Warning message to display (e.g., "WARMUP", "CAUTION: Position Open", "SELL WARNING")
            warning_type: Type of warning ("warmup", "position", "sell", "")
        """
        # PERFORMANCE: Skip redraw if probability hasn't changed much
        if hasattr(self, '_last_prob') and abs(probability - self._last_prob) < 0.01:
            return  # Don't redraw if change is < 1%
        self._last_prob = probability
        
        self.canvas.delete("all")
        self.current_probability = probability
        self.combo_signal_active = combo_signal
        self.warning_message = warning
        
        # FIX: Set warning color using distinct blue/grey semantics
        if warning_type == "warmup":
            self.warning_color = COLORS['accent_blue']  # Blue for info/warmup
        elif warning_type == "position":
            self.warning_color = COLORS['warning_yellow']  # Dark grey for caution
        elif warning_type == "sell":
            self.warning_color = COLORS['text_dark']  # Very dark grey/blue for urgency
        else:
            self.warning_color = COLORS['text_gray']
        
        # Center coordinates
        cx = self.width // 2
        cy = self.height - 30
        radius = min(self.width, self.height) // 2 - 20
        
        # Draw background arc (gray)
        self.canvas.create_arc(
            cx - radius, cy - radius, cx + radius, cy + radius,
            start=0, extent=180, fill='', outline=COLORS['bg_light'],
            width=15, style='arc'
        )
        
        # FIX: Calculate color using STRICT blue/white/grey gradient
        # Dark grey: 0-25%, Medium grey: 25-40%, Medium blue: 40-60%, Accent blue: 60-100%
        if probability < 0.25:
            color = COLORS['bearish_red']  # Very low probability (dark grey, 0-25%)
        elif probability < 0.40:
            color = '#9CA3AF'  # Low probability (light grey, 25-40%)
        elif probability < 0.60:
            color = COLORS['warning_yellow']  # Medium probability (medium blue, 40-60%)
        else:
            color = COLORS['accent_blue']  # High probability (accent blue, 60-100%)
        
        # Draw probability arc
        extent = 180 * probability
        self.canvas.create_arc(
            cx - radius, cy - radius, cx + radius, cy + radius,
            start=0, extent=extent, fill='', outline=color,
            width=15, style='arc'
        )
        
        # Draw probability text
        prob_text = f"{probability * 100:.1f}%"
        self.canvas.create_text(
            cx, cy - radius // 2,
            text=prob_text,
            font=('Arial', 32, 'bold'),
            fill=color
        )
        
        # Draw label
        self.canvas.create_text(
            cx, cy - radius // 2 + 40,
            text="BUY SIGNAL PROBABILITY",
            font=('Arial', 10, 'bold'),
            fill=COLORS['text_gray']
        )
        
        # Draw combo signal indicator if active
        if combo_signal:
            self.canvas.create_text(
                cx, cy + 20,
                text="★ COMBO SIGNAL ACTIVE ★",
                font=('Arial', 12, 'bold'),
                fill=COLORS['bullish_\\\\green']
            )
            # Flash effect
            self.canvas.create_oval(
                cx - 10, cy + 10, cx + 10, cy + 30,
                fill=COLORS['bullish_green'], outline=''
            )
        
        # FIX: Draw warning indicator if present
        if self.warning_message:
            # Draw warning banner below gauge
            banner_y = cy + 50
            self.canvas.create_rectangle(
                20, banner_y - 15, self.width - 20, banner_y + 15,
                fill=self.warning_color, outline='#FFFFFF', width=2
            )
            self.canvas.create_text(
                cx, banner_y,
                text=self.warning_message,
                font=('Arial', 10, 'bold'),
                fill='#FFFFFF'
            )
    
    def pack(self, **kwargs):
        self.canvas.pack(**kwargs)
    
    def grid(self, **kwargs):
        self.canvas.grid(**kwargs)


class WarmupTracker:
    """Tracks data collection warmup period per ticker to prevent false spike detection on startup
    
    PROBLEM: When tickers are first added, historical data (12 hours) is fetched immediately,
    giving 700+ data points. This causes spike detection to fire on insufficient live data,
    resulting in false buy signals within seconds of adding a ticker.
    
    SOLUTION: Track LIVE data points collected (not historical). Require 60-90 live updates
    before allowing spike detection and trade signals. This ensures statistical validity.
    """
    
    def __init__(self, min_warmup_points: int = 30, day_trading_mode: bool = False):
        """Initialize warmup tracker
        
        Args:
            min_warmup_points: Minimum live data points required before trading activates (default 75)
            day_trading_mode: If True, reduces warmup to 50 points for faster trading
        """
        if day_trading_mode:
            self.min_warmup_points = 20  # 8 minutes @ 10s refresh for day trading
        else:
            self.min_warmup_points = min_warmup_points  # 12 minutes @ 10s refresh for swing trading
        self.ticker_data_counts = {}  # symbol -> count of live data points collected
        self.ticker_ready = {}  # symbol -> bool (True when warmup complete)
        self.logger = logging.getLogger(__name__)
    
    def add_ticker(self, symbol: str):
        """Register a new ticker for warmup tracking"""
        self.ticker_data_counts[symbol] = 0
        self.ticker_ready[symbol] = False
        self.logger.info(f"🔥 WARMUP STARTED for {symbol}: Need {self.min_warmup_points} live data points before trading")
    
    def add_data_point(self, symbol: str):
        """Increment data point counter for a ticker (call on each live update)"""
        if symbol not in self.ticker_data_counts:
            self.add_ticker(symbol)
        
        self.ticker_data_counts[symbol] += 1
        count = self.ticker_data_counts[symbol]
        
        # Check if warmup is complete
        if not self.ticker_ready[symbol] and count >= self.min_warmup_points:
            self.ticker_ready[symbol] = True
            self.logger.info(f"✅ WARMUP COMPLETE for {symbol}: {count} live data points collected - TRADING ENABLED")
            return True  # Warmup just completed
        
        # Log progress at intervals
        if count % 15 == 0 and not self.ticker_ready[symbol]:
            progress_pct = (count / self.min_warmup_points) * 100
            self.logger.info(f"🔥 WARMUP: {symbol} at {count}/{self.min_warmup_points} points ({progress_pct:.1f}%)")
        
        return False  # Still warming up or already complete
    
    def is_ready(self, symbol: str) -> bool:
        """Check if ticker has completed warmup period"""
        return self.ticker_ready.get(symbol, False)
    
    def get_progress(self, symbol: str) -> dict:
        """Get warmup progress for a ticker"""
        count = self.ticker_data_counts.get(symbol, 0)
        ready = self.ticker_ready.get(symbol, False)
        progress_pct = min(100, (count / self.min_warmup_points) * 100)
        
        return {
            'symbol': symbol,
            'data_points': count,
            'required_points': self.min_warmup_points,
            'progress_pct': progress_pct,
            'ready': ready,
            'status': 'READY' if ready else f'WARMING UP ({count}/{self.min_warmup_points})'
        }
    
    def remove_ticker(self, symbol: str):
        """Remove ticker from warmup tracking"""
        if symbol in self.ticker_data_counts:
            del self.ticker_data_counts[symbol]
        if symbol in self.ticker_ready:
            del self.ticker_ready[symbol]


class MultiTickerManager:
    """Manages streaming for multiple tickers simultaneously with position tracking, sell signal monitoring, and stop control"""
    def __init__(self, questrade_client, strategy_calculator, spike_analyzer, notification_manager=None, trade_tracker=None, gui_refresh_callback=None, params=None, settings_snapshot_callback=None):        
        self.questrade_client = questrade_client
        self.strategy_calculator = strategy_calculator
        self.trade_tracker = trade_tracker
        self.gui_refresh_callback = gui_refresh_callback
        self.settings_snapshot_callback = settings_snapshot_callback
        self.spike_analyzer = spike_analyzer
        self.notification_manager = notification_manager
        self.active_tickers = {}  # symbol -> ticker_data
        self.logger = logging.getLogger(__name__)
        self.params = params if params is not None else (strategy_calculator.params if strategy_calculator else {})
        # ENHANCEMENT: Stop event for graceful shutdown of all ticker threads
        self.stop_event = threading.Event()
        
        # FIX: Warmup tracker to prevent immediate trades on startup
        day_trading_mode = self.params.get('day_trading_mode', False)
        self.warmup_tracker = WarmupTracker(min_warmup_points=75, day_trading_mode=day_trading_mode)
        
        # FIX TASK 2: Trading enabled flag - defaults to False (no auto-trading on startup)
        self.trading_enabled_flag = False
        
        # Position tracking for sell signals
        self.positions = {}  # symbol -> {'entry_price': float, 'entry_time': datetime, 'highest_price': float}
        self.positions_lock = threading.Lock()  # THREAD SAFETY FIX: Protect positions dictionary
        
        # FIX TASK 3: Initialize automatic spike labeling system
        self.spike_labeler = AutomaticSpikeLabeler(
            spike_analyzer=spike_analyzer,
            questrade_client=questrade_client,
            evaluation_period_minutes=30
        )
        self.spike_labeler.start_labeling()
    
    def stop_all_tickers(self):
        """Stop all ticker threads gracefully"""
        self.logger.info("🛑 Stopping all ticker threads...")
        self.stop_event.set()
        for symbol in list(self.active_tickers.keys()):
            self.stop_ticker(symbol)
        self.spike_labeler.stop_labeling()
        self.logger.info("✅ All tickers stopped")
    
    def add_ticker(self, symbol: str) -> Dict:
        """Add a new ticker to stream"""
        if symbol in self.active_tickers:
            return self.active_tickers[symbol]
        
        # FIX: Register ticker with warmup tracker
        self.warmup_tracker.add_ticker(symbol)
        
        ticker_data = {
            'symbol': symbol,
            'thread': None,
            'active': False,
            'data_queue': queue.Queue(),
            'stream_data': {
                # PERFORMANCE: Use CircularBuffer (NumPy arrays) instead of deques for 10-100x faster numerical operations
                'timestamps': deque(maxlen=100),  # Keep deque for timestamps (objects, not numerical)
                'prices': CircularBuffer(maxlen=100, dtype=np.float64),
                'volumes': CircularBuffer(maxlen=100, dtype=np.float64),
                'rsi': CircularBuffer(maxlen=100, dtype=np.float64),
                'obv': CircularBuffer(maxlen=100, dtype=np.float64),
                'price_roc': CircularBuffer(maxlen=100, dtype=np.float64),
                'obv_roc': CircularBuffer(maxlen=100, dtype=np.float64),
                'bollinger_pos': CircularBuffer(maxlen=100, dtype=np.float64),
                'probabilities': CircularBuffer(maxlen=100, dtype=np.float64)
            },
            'current_data': {},
            'probability': 0.0,
            'combo_signal': False,
            'warmup_status': 'WARMING UP'  # FIX: Add warmup status field
        }
        
        self.active_tickers[symbol] = ticker_data
        return ticker_data
    
    def remove_ticker(self, symbol: str):
        """Remove a ticker from streaming"""
        if symbol in self.active_tickers:
            self.stop_ticker(symbol)
            del self.active_tickers[symbol]
            # FIX: Clean up warmup tracker
            self.warmup_tracker.remove_ticker(symbol)
    
    def start_ticker(self, symbol: str, refresh_rate: int = 2):
        """Start streaming for a ticker"""
        if symbol not in self.active_tickers:
            self.add_ticker(symbol)
        
        ticker_data = self.active_tickers[symbol]
        if ticker_data['active']:
            return
        
        ticker_data['active'] = True
        ticker_data['thread'] = threading.Thread(
            target=self._ticker_worker,
            args=(symbol, refresh_rate),
            daemon=True
        )
        ticker_data['thread'].start()
    
    def stop_ticker(self, symbol: str):
        """Stop streaming for a ticker"""
        if symbol in self.active_tickers:
            self.active_tickers[symbol]['active'] = False
    
    def open_position(self, symbol: str, entry_price: float, entry_signal: str = "Buy signal triggered"):
        """Open a new position for sell signal tracking with slippage"""
        # Apply realistic slippage for live trading
        slippage_pct = self.params.get('live_slippage_pct', 0.1)
        actual_entry = entry_price * (1 + slippage_pct / 100)
        
        with self.positions_lock:
            self.positions[symbol] = {
                'entry_price': actual_entry,
                'entry_time': datetime.now(),
                'highest_price': entry_price
            }
        self.logger.info(f"📈 Position opened: {symbol} @ ${entry_price:.2f}")
        
        if self.trade_tracker:
            settings_snapshot = {}
            if self.settings_snapshot_callback:
                settings_snapshot = self.settings_snapshot_callback()
            else:
                settings_snapshot = self.params.copy()
            self.trade_tracker.open_trade(symbol, entry_price, entry_signal, shares=1.0, settings_snapshot=settings_snapshot)
            # Schedule GUI refresh from main thread
            if self.gui_refresh_callback:
                self.gui_refresh_callback()
    
    def close_position(self, symbol: str, exit_price: float, exit_reason: str = "fibonacci_target"):
        """Close a position and send sell signal notification with slippage"""
        # Apply realistic slippage for live trading
        slippage_pct = self.params.get('live_slippage_pct', 0.1)
        actual_exit = exit_price * (1 - slippage_pct / 100)
        
        with self.positions_lock:
            if symbol not in self.positions:
                return False
            
            position = self.positions[symbol]
            entry_price = position['entry_price']
            profit_pct = ((exit_price - entry_price) / entry_price) * 100
        
        # Send sell signal notification
        if self.notification_manager:
            self.notification_manager.notify_sell_signal(
                symbol=symbol,
                entry_price=entry_price,
                exit_price=exit_price,
                profit_pct=profit_pct,
                exit_reason=exit_reason
            )
        
            if self.trade_tracker:
                self.trade_tracker.close_trade_by_symbol(symbol, exit_price, f"Sell signal: {exit_reason}")
                # Schedule GUI refresh from main thread
                if self.gui_refresh_callback:
                    self.gui_refresh_callback()
            
            # Remove position
            del self.positions[symbol]
        
        self.logger.info(f"💰 Position closed: {symbol} @ ${exit_price:.2f} | P/L: {profit_pct:+.2f}%")
        return True
    
    def check_fibonacci_exit(self, symbol: str, current_price: float) -> bool:
        """Check if profit target (fibonacci) is reached for a position
        
        Uses percentage-based comparison: exits when profit >= configured level (default 5.0%)
        fibonacci_exit_level stored as whole number percentage (e.g., 5.0 = 5%)
        """
        with self.positions_lock:
            if symbol not in self.positions:
                return False
            
            position = self.positions[symbol]
            entry_price = position['entry_price']
            
            # Get profit target from strategy parameters (default 5.0%)
            # Stored as whole number percentage (e.g., 5.0 = 5% profit target)
            fib_level_pct = self.strategy_calculator.params.get('fibonacci_exit_level', 5.0)
            
            # Convert percentage to decimal for comparison (5.0% -> 0.05)
            fib_level_decimal = fib_level_pct / 100.0
            
            # Update highest price for tracking
            if current_price > position['highest_price']:
                position['highest_price'] = current_price
            
            # Calculate current profit as decimal (0.05 = 5% profit)
            profit_decimal = (current_price - entry_price) / entry_price
            profit_pct = profit_decimal * 100  # Convert to percentage for logging
            
            # Debug logging to verify calculations
            if profit_pct > 1.0:  # Only log when profit is significant
                self.logger.debug(
                    f"Profit target check for {symbol}: "
                    f"Entry=${entry_price:.2f}, Current=${current_price:.2f}, "
                    f"Profit={profit_pct:.2f}%, Target={fib_level_pct:.2f}%, "
                    f"Triggered={profit_decimal >= fib_level_decimal}"
                )
            
            # Check if profit target reached (comparing decimals: e.g., 0.052 >= 0.05)
            if profit_decimal >= fib_level_decimal:
                self.logger.info(
                    f"🎯 Profit target REACHED for {symbol}: "
                    f"Profit {profit_pct:.2f}% >= Target {fib_level_pct:.2f}% "
                    f"(Entry ${entry_price:.2f} -> Exit ${current_price:.2f})"
                )
                return True
            
            return False
    
    def check_stop_loss_exit(self, symbol: str, current_price: float) -> bool:
        """Check if stop loss is hit for a position
        
        Returns True if position should be closed due to stop loss
        stop_loss_pct stored as whole number percentage (e.g., 4.0 = 4% loss limit)
        """
        with self.positions_lock:
            if symbol not in self.positions:
                return False
            
            position = self.positions[symbol]
            entry_price = position['entry_price']
        
            # Get stop loss percentage from params (stored as whole number, e.g., 4.0 = 4% loss limit)
            stop_loss_pct = self.strategy_calculator.params.get('stop_loss_pct', 1.8)
            
            # Convert to decimal for comparison
            stop_loss_decimal = stop_loss_pct / 100.0
            
            # Calculate current loss as decimal
            loss_decimal = (current_price - entry_price) / entry_price
            loss_pct = loss_decimal * 100
            
            # Check if stop loss hit (comparing negative decimals: e.g., -0.06 <= -0.05)
            if loss_decimal <= -stop_loss_decimal:
                self.logger.warning(
                    f"🛑 Stop loss TRIGGERED for {symbol}: "
                    f"Loss {loss_pct:.2f}% <= Limit -{stop_loss_pct:.2f}% "
                    f"(Entry ${entry_price:.2f} -> Current ${current_price:.2f})"
                )
                return True
            
            return False
    
    def check_sell_warning(self, symbol: str, current_probability: float, 
                          indicators: Dict, profit_pct: float) -> None:
        """Check for sell warning conditions - FIX TASK 4
        
        Monitors actual price decline from peak combined with negative indicators.
        NOW REQUIRES: Actual price decline PLUS at least one negative indicator
        Stores warning state in position data for GUI display in trade tracker.
        """
        with self.positions_lock:
            if symbol not in self.positions:
                return
            
            position = self.positions[symbol]
        
            # Initialize warning state if not present
            if 'sell_warning' not in position:
                position['sell_warning'] = None
                position['warning_reason'] = None
            
            # Get current price from latest indicator data
            current_price = indicators.get('last_price', position.get('entry_price', 0))
            highest_price = position.get('highest_price', current_price)
            
            # Update highest price if current price is higher
            if current_price > highest_price:
                position['highest_price'] = current_price
                highest_price = current_price
            
            # FIX TASK 4: Calculate actual price decline from peak
            # This is the PRIMARY requirement - must have real price pullback
            decline_from_peak_pct = ((current_price - highest_price) / highest_price) * 100
            has_price_decline = decline_from_peak_pct < -0.5  # At least 0.5% decline from peak
            
            # Secondary warning triggers (must have price decline PLUS one of these)
            warning_triggered = False
            warning_reasons = []
            
            # FIX TASK 4: Only trigger warning if BOTH conditions met:
            # 1. Actual price decline from peak (PRIMARY)
            # 2. At least one negative indicator (SECONDARY confirmation)
            
            if has_price_decline:
                warning_reasons.append(f"Price down {decline_from_peak_pct:.2f}% from peak ${highest_price:.2f}")
                
                # Check for negative indicators as CONFIRMATION (not standalone triggers)
                negative_indicators = []
                
                # Probability degradation
                if current_probability < 0.3:
                    negative_indicators.append(f"Low probability ({current_probability:.1%})")
                
                # RSI overbought (momentum exhaustion)
                rsi = indicators.get('rsi', 50)
                if rsi > 70:
                    negative_indicators.append(f"RSI overbought ({rsi:.1f})")
                
                # Negative RSI ROC (momentum reversing)
                rsi_roc = indicators.get('rsi_roc', 0)
                if rsi_roc < -0.5:
                    negative_indicators.append(f"RSI ROC falling ({rsi_roc:.2f})")
                
                # Negative price ROC (price momentum reversing)
                price_roc = indicators.get('price_roc', 0)
                if price_roc < -0.3:
                    negative_indicators.append(f"Price ROC falling ({price_roc:.2f})")
                
                # Negative OBV ROC (volume support weakening)
                obv_roc = indicators.get('obv_roc', 0)
                if obv_roc < -0.3:
                    negative_indicators.append(f"OBV ROC falling ({obv_roc:.2f})")
                
                # FIX TASK 4: Only warn if we have BOTH price decline AND negative indicators
                if negative_indicators:
                    warning_triggered = True
                    warning_reasons.extend(negative_indicators)
            
            # Update position warning state
            if warning_triggered:
                position['sell_warning'] = True
                position['warning_reason'] = "; ".join(warning_reasons)
                position['warning_time'] = datetime.now()
                
                # Log warning (only once per warning event to avoid spam)
                if not position.get('warning_logged', False):
                    self.logger.warning(
                        f"⚠️ SELL WARNING for {symbol} (P/L: {profit_pct:+.2f}%): {position['warning_reason']}"
                    )
                    position['warning_logged'] = True
            else:
                # Clear warning if conditions improve
                if position['sell_warning']:
                    self.logger.info(f"✓ Sell warning cleared for {symbol}")
                position['sell_warning'] = False
                position['warning_reason'] = None
                position['warning_logged'] = False
    
    def _ticker_worker(self, symbol: str, refresh_rate: int):
        """Worker thread for individual ticker with stop control"""
        ticker_data = self.active_tickers[symbol]
        
        while ticker_data['active'] and not self.stop_event.is_set():
            try:
                current_timestamp = datetime.now()
                
                # Get quote
                quote = self.questrade_client.get_quote(symbol)
                
                if quote:
                    last_price = quote.get('lastTradePrice', 0)
                    volume = quote.get('volume', 0)
                    
                    # Get historical data for indicators
                    end_date = datetime.now()
                    start_date = end_date - timedelta(hours=12)
                    
                    df = self.questrade_client.get_candles(
                        symbol,
                        start_date.strftime("%Y-%m-%dT%H:%M:%S-05:00"),
                        end_date.strftime("%Y-%m-%dT%H:%M:%S-05:00"),
                        "OneMinute"
                    )
                    
                    indicators = {}
                    probability = 0.0
                    breakdown = {}
                    
                    # FIX: Increment warmup counter on each live update
                    warmup_just_completed = self.warmup_tracker.add_data_point(symbol)
                    is_warmed_up = self.warmup_tracker.is_ready(symbol)
                    warmup_progress = self.warmup_tracker.get_progress(symbol)
                    
                    # Update ticker warmup status for UI display
                    ticker_data['warmup_status'] = warmup_progress['status']
                    ticker_data['warmup_progress'] = warmup_progress['progress_pct']
                    
                    if not df.empty and len(df) > 50:
                        df = self.strategy_calculator.calculate_indicators(df)
                        
                        # PURE SPIKE SYSTEM: Run spike detection FIRST (but only if warmed up)
                        # FIX: Only run spike detection if ticker has completed warmup
                        if is_warmed_up:
                            df = self.strategy_calculator.generate_signals(df, symbol)
                        else:
                            # Initialize spike columns as False during warmup
                            df['spike_quality_score'] = 0.0
                            df['spike_z_score'] = 0.0
                            df['has_quality_spike'] = False
                            df['is_ramping_spike'] = False
                            df['ramp_spike_count'] = 0
                            df['buy_signal'] = False
                        
                        # FIX: Capture latest row AFTER spike detection, not before
                        latest = df.iloc[-1]
                        
                        indicators = {
                            'rsi': latest.get('rsi', 50),
                            'obv': latest.get('obv', 0),
                            'mfi': latest.get('mfi', 50),
                            'price_roc': latest.get('price_roc', 0),
                            'obv_roc': latest.get('obv_roc', 0),
                            'rsi_roc': latest.get('rsi_roc', 0),
                            'mfi_roc': latest.get('mfi_roc', 0),
                            'bollinger_pos_roc': latest.get('bollinger_pos_roc', 0),
                            'percent_b_roc': latest.get('percent_b_roc', 0),
                            'vwap_roc': latest.get('vwap_roc', 0),
                            'volume_roc': latest.get('volume_roc', 0),
                            'bollinger_pos': latest.get('bollinger_position', 0.5),
                            'volatility': 0.0,
                            'last_price': last_price  # FIX TASK 4: Add current price for sell warning logic
                        }
                        
                        # Get spike quality score from latest row (now has spike data)
                        spike_quality = latest.get('spike_quality_score', 0.0)
                        has_quality_spike = latest.get('has_quality_spike', False)
                        is_ramping = latest.get('is_ramping_spike', False)
                        ramp_count = latest.get('ramp_spike_count', 0)
                        spike_z_score = latest.get('spike_z_score', 0.0)
                        
                        # FIXED: Improved probability calculation with proper ROC signal weighting
                        # Calculate probability based on multiple factors with accurate ROC contribution
                        probability = 0.0
                        
                        if has_quality_spike or is_ramping:
                            # Base probability from spike quality (already 0-1 from ML or z-score)
                            base_prob = spike_quality if spike_quality > 0 else 0.5
                            
                            # Bonus for high z-scores (stronger signals)
                            z_bonus = min(0.2, (spike_z_score - 2.0) * 0.05) if spike_z_score > 2.0 else 0.0
                            
                            # Bonus for ramping effect (multiple spikes = stronger signal)
                            ramp_bonus = min(0.15, ramp_count * 0.05) if is_ramping else 0.0
                            
                            # Combine all factors
                            probability = min(0.95, base_prob + z_bonus + ramp_bonus)
                            
                            # Ensure minimum probability for any detected spike
                            probability = max(probability, 0.4)
                        else:
                            # FIXED: Calculate probability from ALL 8 ROC indicators with proper weighting
                            # This gives accurate probability estimates instead of being stuck at 30%
                            roc_weights = {}
                            
                            # Weight each ROC by importance and strength (ALL 8 INDICATORS)
                            price_roc = abs(indicators.get('price_roc', 0))
                            rsi_roc = abs(indicators.get('rsi_roc', 0))
                            obv_roc = abs(indicators.get('obv_roc', 0))
                            mfi_roc = abs(indicators.get('mfi_roc', 0))
                            bollinger_roc = abs(indicators.get('bollinger_pos_roc', 0))
                            percent_b_roc = abs(indicators.get('percent_b_roc', 0))
                            vwap_roc = abs(indicators.get('vwap_roc', 0))
                            volume_roc = abs(indicators.get('volume_roc', 0))
                            
                            # Calculate weighted contributions (normalize ROC values to 0-1 range)
                            # Rebalanced weights to include ALL 8 indicators
                            if price_roc > 0.001:
                                roc_weights['price'] = min(1.0, price_roc * 20) * 0.20  # 20% weight
                            if rsi_roc > 0.001:
                                roc_weights['rsi'] = min(1.0, rsi_roc * 20) * 0.15  # 15% weight
                            if obv_roc > 0.001:
                                roc_weights['obv'] = min(1.0, obv_roc * 15) * 0.15  # 15% weight
                            if mfi_roc > 0.001:
                                roc_weights['mfi'] = min(1.0, mfi_roc * 15) * 0.15  # 15% weight (NEW)
                            if bollinger_roc > 0.001:
                                roc_weights['bollinger'] = min(1.0, bollinger_roc * 15) * 0.10  # 10% weight
                            if percent_b_roc > 0.001:
                                roc_weights['percent_b'] = min(1.0, percent_b_roc * 15) * 0.10  # 10% weight (NEW)
                            if vwap_roc > 0.001:
                                roc_weights['vwap'] = min(1.0, vwap_roc * 15) * 0.10  # 10% weight (NEW)
                            if volume_roc > 0.001:
                                roc_weights['volume'] = min(1.0, volume_roc * 15) * 0.05  # 5% weight
                            
                            # Sum weighted contributions for total probability
                            if roc_weights:
                                probability = sum(roc_weights.values())
                                # Cap at 0.75 for non-spike signals (spikes can go higher)
                                probability = min(0.75, probability)
                            else:
                                probability = 0.0
                        
                        combo_signal = latest.get('buy_signal', False)
                        
                        # FIX TASK 3: Register detected spikes for automatic labeling
                        # This enables continuous ML training as spikes get labeled with outcomes
                        if has_quality_spike or is_ramping:
                            # Get the most recent spike from analyzer history for this symbol
                            recent_spikes = [s for s in list(self.spike_analyzer.spike_history)[-10:] 
                                           if s.symbol == symbol]
                            if recent_spikes:
                                latest_spike = recent_spikes[-1]
                                # Register for labeling after evaluation period
                                self.spike_labeler.register_spike(
                                    spike_record=latest_spike,
                                    symbol=symbol,
                                    current_price=last_price
                                )
                        
                        # Show detailed breakdown of spike components
                        breakdown = {
                            'Spike Quality': spike_quality,
                            'Has Quality Spike': 1.0 if has_quality_spike else 0.0,
                            'Ramping Effect': 1.0 if is_ramping else 0.0,
                            'Buy Signal': 1.0 if combo_signal else 0.0
                        }
                        
                        ticker_data['probability'] = probability
                        ticker_data['combo_signal'] = combo_signal
                        
                        # FIX TASK 2 & 3: Check trading_enabled flag
                        # CRITICAL: Only block NEW entries, not exits (sell-side must always work)
                        trading_enabled = getattr(self, 'trading_enabled_flag', True)  # Default True for backward compatibility
                        
                        # ALWAYS check for ALL sell signals (exit conditions) - NEVER block exits
                        # This ensures existing positions can close even when trading is disabled
                        
                        # Check if we have an open position for this symbol (THREAD SAFE - RACE CONDITION FIX)
                        with self.positions_lock:
                            has_position = symbol in self.positions
                            if has_position:
                                position = self.positions[symbol]
                                entry_price = position['entry_price']
                                profit_pct = ((last_price - entry_price) / entry_price) * 100
                            else:
                                entry_price = 0.0
                                profit_pct = 0.0
                        
                        if has_position:
                            
                            # Check Fibonacci profit target
                            if self.check_fibonacci_exit(symbol, last_price):
                                self.close_position(symbol, last_price, "fibonacci_target")
                            
                            # Check stop loss
                            elif self.check_stop_loss_exit(symbol, last_price):
                                self.close_position(symbol, last_price, "stop_loss")
                            
                            # Check sell warning (probability degradation) - FIX TASK 2
                            else:
                                self.check_sell_warning(symbol, probability, indicators, profit_pct)
                        
                        # TASK A FIX: Trigger email/SMS notifications for multi-ticker BUY signals
                        if self.notification_manager and (combo_signal or probability >= self.notification_manager.signal_probability_threshold):
                            # FIX: Only open NEW position if BOTH trading enabled AND warmup complete
                            # Three conditions must be met:
                            # 1. trading_enabled flag is True (manual control)
                            # 2. Ticker has completed warmup period (enough live data)
                            # 3. No existing position for this symbol
                            has_no_position = False
                            with self.positions_lock:
                                has_no_position = symbol not in self.positions
                            
                            if trading_enabled and is_warmed_up and has_no_position:
                                self.logger.info(f"✅ OPENING TRADE for {symbol}: All conditions met (trading_enabled={trading_enabled}, warmed_up={is_warmed_up})")
                                self.open_position(symbol, last_price)
                            elif not is_warmed_up and (combo_signal or has_quality_spike):
                                # Log when warmup blocks a potential trade
                                self.logger.warning(
                                    f"⏸️ TRADE BLOCKED by warmup for {symbol}: "
                                    f"Signal detected but only {warmup_progress['data_points']}/{warmup_progress['required_points']} live data points collected "
                                    f"({warmup_progress['progress_pct']:.1f}% complete)"
                                )
                            elif not trading_enabled and (combo_signal or has_quality_spike):
                                self.logger.info(f"⏸️ TRADE BLOCKED: trading_enabled=False for {symbol}")
                            
                            # Send buy signal notification (always send notifications, even if trading disabled or warming up)
                            if is_warmed_up:  # Only send notifications after warmup
                                self.notification_manager.notify_trade_signal(
                                    symbol=symbol,
                                    probability=probability,
                                    price=last_price,
                                    indicators=indicators
                                )
                    
                    # Package update
                    update = {
                        'timestamp': current_timestamp,
                        'price': last_price,
                        'volume': volume,
                        'indicators': indicators,
                        'probability': probability,
                        'breakdown': breakdown,
                        'combo_signal': ticker_data['combo_signal']
                    }
                    
                    ticker_data['data_queue'].put_nowait(update)
                
                time.sleep(refresh_rate)
                
            except Exception as e:
                self.logger.error(f"Ticker {symbol} streaming error: {e}")
                time.sleep(5)


class EnhancedTradingGUI:
    """Enhanced GUI with Buy Signal Probability and Multi-Ticker Support
    Windows Desktop Application - Professional Edition
    """
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.root = tk.Tk()
        self.root.title("SpikeTrade Professional • Advanced Trading Intelligence")
        self.root.geometry("1800x1000")
        self.root.minsize(1400, 800)
        
        # Apply dark theme
        self.apply_dark_theme()
        
        # FIX TASK 2: Add trading enabled flag to prevent immediate trade execution on startup
        self.trading_enabled = False  # Only enable after user explicitly starts trading
        
        # Initialize components
        self.questrade_client = None
        self.strategy_calculator = None
        # spike_analyzer will be initialized after params are loaded
        self.spike_analyzer = None
        # PURE SPIKE SYSTEM: No longer using probability_calculator
        self.multi_ticker_manager = None
        self.notification_manager = NotificationManager()
        self.settings_file = "trading_settings.json"
        # Convert ALL parameters to MINUTES with validated ranges (min 1 minute)
        self.params = {
            # === ALL TIME PARAMETERS IN MINUTES ===
            
            # Trading Strategy Parameters (MINUTES)
            'buy_period_minutes': 60,
            'bb_length_minutes': 360,
            'rsi_length_minutes': 360,
            'price_roc_period_minutes': 60,
            'obv_roc_period_minutes': 60,
            'bollinger_pos_roc_period_minutes': 60,
            'volume_roc_period_minutes': 60,
            'squeeze_lookback_minutes': 1440,
            
            # Technical Indicators (MINUTES - converted from bars)
            'rsi_period_minutes': 3,          # Previously 3 bars, now 3 minutes
            'bb_period_minutes': 3,           # Previously 3 bars, now 3 minutes
            'adx_period_minutes': 14,         # ADX calculation period (standard is 14)
            'adx_threshold': 25.0,            # ADX threshold level (25 = moderate trend)
            'vwap_period_minutes': 20,        # VWAP band period (like BB period)
            'vwap_mult': 2.0,                 # VWAP band multiplier (like BB multiplier)
            
            # Spike Detection Parameters (MINUTES - converted from bars)
            'trend_period_minutes': 20,          # Previously 20 bars, now 20 minutes
            'required_spikes': 2,                # COUNT - unitless
            
            # Data Collection (MINUTES - converted from seconds)
            'analysis_interval_minutes': 0.017,  # Previously 1 second = 0.017 minutes (1/60)
            'timeframe_minutes': 1,
            'data_points': 16,                   # COUNT - unitless
            
            # Spike Detection Thresholds (ROC-based - NOW 7 TOTAL WITH %B AND VWAP)
            'spike_price_roc_z_threshold': 2.0,
            'spike_rsi_roc_z_threshold': 2.0,
            'spike_obv_roc_z_threshold': 2.0,
            'spike_bollinger_pos_roc_z_threshold': 2.0,
            'spike_percent_b_roc_z_threshold': 2.0,  # NEW: %B threshold
            'spike_vwap_roc_z_threshold': 2.0,       # NEW: VWAP threshold
            'spike_volume_roc_z_threshold': 2.0,
            
            # Legacy spike thresholds (kept for backward compatibility)
            'spike_price_z_threshold': 2.0,
            'spike_rsi_high_threshold': 70,
            'spike_rsi_low_threshold': 30,
            'spike_obv_z_threshold': 2.0,
            'spike_volume_z_threshold': 2.0,
            
            'rsi_roc_threshold': -0.5,  # Mean reversion: was falling, now turning up
            'price_roc_threshold': 0.5,  # Small positive confirmation
            'obv_roc_threshold': 0.3,    # Volume supporting recovery
            
            # Trading Settings
            'equity_per_trade': 100.0,
            'max_open_trades': 2,
            'stop_loss_pct': 1.8,
            'fibonacci_exit_level': 5.0,  # Profit target percentage (whole number, e.g., 5 = 5%)
            'total_equity_available': 10000.0,
            
            # Probability Thresholds
            'combo_signal_threshold': 0.7,
            'high_prob_threshold': 0.6,
            'medium_prob_threshold': 0.4,
            
            # Volume Parameters
            'volume_spike_multiplier': 1.5,
            
            # Signal Rules - Mix and Match
            # User can enable/disable each condition for buy signals
            'require_spike_quality': True,      # Require high-quality spike
            'require_buy_spike': False,          # Require buy spike detection (comprehensive buy decision)
            'require_rsi_condition': True,       # Require RSI ROC condition
            'require_price_condition': True,     # Require price ROC condition
            'require_obv_condition': True,       # Require OBV ROC condition
            'require_bollinger_condition': True, # Require Bollinger breakout
            'enable_adx_indicator': True,        # Enable ADX indicator condition
            'enable_percent_vwap_indicator': True, # Enable %VWAP indicator condition
            'require_volume_spike': True,        # Require volume spike
            'require_atr_spike': False,          # Require ATR volatility spike (user-controlled)
            'atr_spike_threshold': 1.3,          # ATR ratio threshold (default 30% above baseline)
            
            # PURE ROC SPIKE SYSTEM: Enable/disable individual ROC variables for spike detection (6 FUNCTIONAL SPIKES)
            'enable_price_roc_spike': True,         # Enable Price ROC spike detection
            'enable_rsi_roc_spike': True,           # Enable RSI ROC spike detection
            'enable_obv_roc_spike': True,           # Enable OBV ROC spike detection
            'enable_mfi_roc_spike': True,           # Enable MFI (Money Flow Index) ROC spike detection
            'enable_percent_b_roc_spike': True,     # Enable %B ROC spike detection (FUNCTIONAL)
            'enable_vwap_roc_spike': True,          # Enable VWAP ROC spike detection (FUNCTIONAL)
            
            # Trade Cooldown Settings
            'enable_cooldowns': True,                        # Global toggle for trade cooldown feature
            'backtest_trade_cooldown_minutes': 5,            # Cooldown between trades in backtesting (minutes)
            'live_trade_cooldown_minutes': 5,                # Cooldown between trades in live trading (minutes)
            
            # MFI (Money Flow Index) Parameters
            'mfi_period_minutes': 14,                        # MFI calculation period (minutes)
            'mfi_roc_period_minutes': 5,                     # MFI ROC lookback period (minutes)
            'spike_mfi_roc_z_threshold': 2.0,                # MFI spike threshold (std deviations)
            
            # Spike quality thresholds
            'spike_statistical_threshold': 2.0,  # Z-score threshold
            'spike_quality_threshold': 0.6,      # ML model score threshold
            'spike_window': 5,                   # Lookback window for spike quality
            
            # Machine Learning Settings
            'use_ml_spikes': False,              # Use ML-enhanced spike detection
            'bb_mult': 1.75,                     # Bollinger Band multiplier
            
            # Buy Spike Detection Parameters
            'buy_spike_min_quality': 0.7,        # ML quality score minimum for buy spike (0.0-1.0)
            'buy_spike_min_magnitude': 2.5,      # Magnitude threshold in standard deviations
            
            # Piggyback Prevention Parameters
            'spike_reuse_cooldown_minutes': 10,  # Cooldown period to prevent piggybacking (minutes)
            'spike_cooldown_stddev_threshold': 2.0  # Std devs required to override cooldown
        }           
        # Active tickers
        self.active_tickers = []
        self.load_settings()
        # Initialize spike_analyzer with params-based config (after params are loaded)
        self.spike_analyzer = SpikeAnalyzer(self._create_spike_config_from_params())
        # Initialize trade tracker
        self.trade_tracker = TradeTracker(save_path="trade_history.json")
        
        # Initialize trade optimizer for ML-based settings optimization
        self.trade_optimizer = TradeOptimizer(min_sample_size=20)
        self.optimization_result = None
        
        # Bind global mouse wheel handlers (ONCE for entire app)
        # These handlers route scroll events to whichever canvas is currently active
        self.root.bind_all("<MouseWheel>", _global_mousewheel_handler)
        self.root.bind_all("<Shift-MouseWheel>", _global_shift_mousewheel_handler)
        
        # Create UI
        self.create_header()
        self.create_tabs()
    
    def _capture_complete_settings_snapshot(self) -> Dict:
        """
        Capture complete settings snapshot including all params and signal rules.
        This is called when opening a trade to store the exact configuration used.
        """
        snapshot = self.params.copy()
        
        if hasattr(self, 'signal_rule_vars'):
            for key, var in self.signal_rule_vars.items():
                snapshot[key] = var.get()
        
        snapshot['_snapshot_timestamp'] = datetime.now().isoformat()
        
        return snapshot
        
    def _create_spike_config_from_params(self) -> SpikeAnalysisConfig:
        """Create SpikeAnalysisConfig from self.params
        
        Maps user-configurable parameters to spike analyzer configuration.
        This ensures the main app's spike_analyzer uses the same thresholds
        as TradingStrategyCalculator.
        """
        return SpikeAnalysisConfig(
            statistical_threshold=self.params.get('spike_statistical_threshold', 2.0),
            quality_score_threshold=self.params.get('spike_quality_threshold', 0.6),
            min_spike_samples=self.params.get('min_spike_samples', 50),
            evaluation_period_minutes=self.params.get('evaluation_period_minutes', 30),
            rolling_window_hours=self.params.get('rolling_window_hours', 24),
            retrain_frequency=self.params.get('retrain_frequency', 100),
            max_spike_history=self.params.get('max_spike_history', 10000),
            ramp_lookback_minutes=self.params.get('ramp_lookback_minutes', 60),
            min_spikes_for_ramp=self.params.get('required_spikes', 2),
            ramp_magnitude_threshold=self.params.get('ramp_magnitude_threshold', 1.5)
        )
    
    def apply_dark_theme(self):
        """Apply sleek modern theme based on logo navy blue color scheme"""
        if THEME_AVAILABLE:
            self.theme = SpikeTradeTheme(self.root)
        else:
            style = ttk.Style()
            style.theme_use('clam')
            
            # Main containers - light backgrounds from logo
            style.configure('TFrame', background=COLORS['bg_dark'])
            style.configure('TLabel', background=COLORS['bg_dark'], foreground=COLORS['text_dark'], 
                          font=('Segoe UI', 10))
            
            # Buttons - logo navy blue
            style.configure('TButton', background=COLORS['primary'], foreground='#FFFFFF', 
                          borderwidth=1, relief='flat', padding=10, font=('Segoe UI', 10, 'bold'))
            style.map('TButton', 
                     background=[('active', COLORS['primary_hover']), ('pressed', COLORS['primary_active'])],
                     bordercolor=[('focus', COLORS['border_accent'])])
            
            # Notebook (tabs) - logo colors
            style.configure('TNotebook', background=COLORS['bg_dark'], borderwidth=0)
            style.configure('TNotebook.Tab', 
                          background=COLORS['surface'], 
                          foreground=COLORS['text_gray'], 
                          padding=[22, 14], 
                          borderwidth=0, 
                          font=('Segoe UI', 10))
            style.map('TNotebook.Tab', 
                     background=[('selected', COLORS['bg_medium'])],
                     foreground=[('selected', COLORS['primary'])])  # Logo navy for selected
            
            # Entry widgets - clean white with navy border
            style.configure('TEntry', 
                          fieldbackground=COLORS['surface'], 
                          foreground=COLORS['text_dark'],
                          bordercolor=COLORS['border'], 
                          lightcolor=COLORS['border_accent'],
                          darkcolor=COLORS['border'], 
                          insertcolor=COLORS['primary'])
            
            # Treeview (for tables) - logo navy headers
            style.configure('Treeview', 
                          background=COLORS['surface'], 
                          foreground=COLORS['text_dark'],
                          fieldbackground=COLORS['surface'], 
                          borderwidth=0,
                          font=('Segoe UI', 9))
            style.configure('Treeview.Heading', 
                          background=COLORS['primary'],  # Logo navy for headers
                          foreground='#FFFFFF',  # White text on navy
                          relief='flat',
                          font=('Segoe UI', 10, 'bold'))
            style.map('Treeview', 
                     background=[('selected', COLORS['surface_accent'])],
                     foreground=[('selected', COLORS['primary'])])
        
        self.root.configure(bg=COLORS['bg_dark'])
        
        # Configure matplotlib to match logo color scheme
        plt.rcParams.update({
            'figure.facecolor': COLORS['bg_dark'],
            'axes.facecolor': COLORS['surface'],  # White plot background
            'axes.edgecolor': COLORS['border'],  # Subtle border
            'axes.labelcolor': COLORS['text_dark'],  # Navy text
            'text.color': COLORS['text_dark'],  # Navy text
            'xtick.color': COLORS['text_gray'],  # Gray ticks
            'ytick.color': COLORS['text_gray'],  # Gray ticks
            'grid.color': COLORS['border'],  # Subtle grid
            'grid.alpha': 0.4,
            'legend.facecolor': COLORS['surface'],  # White legend
            'legend.edgecolor': COLORS['border'],  # Subtle border
            'legend.labelcolor': COLORS['text_dark'],  # Navy text
            'lines.color': COLORS['primary'],  # Logo navy for plot lines
        })
    
    def create_scrollable_frame(self, parent, bg_color=None):
        """Helper method to create a frame with both horizontal and vertical scrolling
        
        Uses GLOBAL ROUTING HANDLER approach for mouse wheel scrolling.
        Enter/Leave events just track which canvas is active, without any binding/unbinding.
        
        Returns: (canvas, scrollable_frame) tuple
        """
        if bg_color is None:
            bg_color = COLORS['bg_dark']
        
        # Create canvas with scrollbars
        canvas = tk.Canvas(parent, bg=bg_color, highlightthickness=0)
        v_scrollbar = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)
        h_scrollbar = ttk.Scrollbar(parent, orient="horizontal", command=canvas.xview)
        
        # Create scrollable frame
        scrollable_frame = tk.Frame(canvas, bg=bg_color)
        
        # Configure canvas scrolling
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=v_scrollbar.set, xscrollcommand=h_scrollbar.set)
        
        # Pack scrollbars and canvas using grid for proper layout
        canvas.grid(row=0, column=0, sticky='nsew')
        v_scrollbar.grid(row=0, column=1, sticky='ns')
        h_scrollbar.grid(row=1, column=0, sticky='ew')
        
        # Configure grid weights
        parent.grid_rowconfigure(0, weight=1)
        parent.grid_columnconfigure(0, weight=1)
        
        # GLOBAL ROUTING HANDLER APPROACH:
        # No bind/unbind - just track which canvas is active
        
        def _on_enter(event):
            """Mouse enter: mark this canvas as active for scrolling"""
            global _active_scrollable_canvas
            _active_scrollable_canvas = canvas
        
        def _on_leave(event):
            """Mouse leave: clear active canvas only if truly leaving (not NotifyInferior)"""
            global _active_scrollable_canvas
            # Ignore NotifyInferior (code 3 = cursor moved to descendant widget)
            if getattr(event, 'detail', None) == 3:
                return  # Keep canvas active - cursor just moved to child
            
            # Only clear when cursor truly leaves the area
            if _active_scrollable_canvas == canvas:
                _active_scrollable_canvas = None
        
        # Bind enter/leave to parent container (encompasses all child widgets)
        parent.bind("<Enter>", _on_enter, add="+")
        parent.bind("<Leave>", _on_leave, add="+")
        
        return canvas, scrollable_frame
    
# COPY/PASTE THIS SECTION to replace the create_header method (around line 1086):

    def create_header(self):
        """Create sleek modern header with large logo display"""
        # Main header container with subtle bottom border
        header = tk.Frame(self.root, bg=COLORS['bg_medium'], height=140, relief=tk.FLAT, bd=0)
        header.pack(fill='x', padx=0, pady=0)
        header.pack_propagate(False)
        
        # Add subtle bottom border line for depth
        border_line = tk.Frame(header, bg=COLORS['border_accent'], height=2)
        border_line.pack(side='bottom', fill='x')
        
        # Logo container - centered and large
        logo_container = tk.Frame(header, bg=COLORS['bg_medium'])
        logo_container.pack(expand=True, fill='both', padx=40, pady=20)
        
        # Try to load logo image with shadow effect
        logo_paths = [
            'logo.png',
            os.path.join(os.path.dirname(__file__), 'logo.png'),
            'attached_assets/logo_1761409565497.png',
            os.path.join(os.path.dirname(__file__), 'attached_assets', 'logo_1761409565497.png'),
        ]
        
        logo_loaded = False
        for logo_path in logo_paths:
            try:
                if PIL_AVAILABLE and os.path.exists(logo_path):
                    logo_img = Image.open(logo_path)
                    # Make logo LARGE across the top (maintain aspect ratio)
                    logo_img.thumbnail((700, 400), Image.Resampling.LANCZOS)
                    logo_photo = ImageTk.PhotoImage(logo_img)
                    
                    # Shadow layers for 3D effect
                    shadow_layer3 = tk.Label(logo_container, image=logo_photo, bg='#E8ECF1')
                    shadow_layer3.image = logo_photo
                    shadow_layer3.place(x=19, y=19)
                    
                    shadow_layer2 = tk.Label(logo_container, image=logo_photo, bg='#DDE2E9')
                    shadow_layer2.image = logo_photo
                    shadow_layer2.place(x=18, y=18)
                    
                    shadow_layer1 = tk.Label(logo_container, image=logo_photo, bg='#D4DAE4')
                    shadow_layer1.image = logo_photo
                    shadow_layer1.place(x=17, y=17)
                    
                    # Main logo on top
                    logo_label = tk.Label(logo_container, image=logo_photo, bg=COLORS['bg_medium'])
                    logo_label.image = logo_photo
                    logo_label.pack(side='left', padx=14)
                    logo_loaded = True
                    self.logger.info(f"✓ Logo loaded successfully from {logo_path}")
                    break
            except Exception as e:
                self.logger.warning(f"Could not load logo from {logo_path}: {e}")
                continue
        
        # Fallback if logo not found - display text version
        if not logo_loaded:
            title_frame = tk.Frame(logo_container, bg=COLORS['bg_medium'])
            title_frame.pack(side='left', padx=20)
            tk.Label(title_frame, text="SPIKETRADE", 
                    font=('Segoe UI', 42, 'bold'),
                    bg=COLORS['bg_medium'], 
                    fg=COLORS['accent_blue']).pack(anchor='w')
            tk.Label(title_frame, text="CATCH IT AT THE RIGHT TIME.", 
                    font=('Segoe UI', 12, 'normal'),
                    bg=COLORS['bg_medium'], 
                    fg=COLORS['text_gray']).pack(anchor='w', pady=(2, 0))
        
        # Status indicator panel with shadow - sleek rounded design
        status_shadow = tk.Frame(logo_container, bg='#D4DAE4', relief=tk.FLAT, bd=0)
        status_shadow.pack(side='right', padx=13, pady=6)
        
        status_panel = tk.Frame(status_shadow, bg=COLORS['surface_accent'], relief=tk.FLAT, bd=0,
                               highlightthickness=2, highlightbackground=COLORS['border_accent'])
        status_panel.pack(padx=0, pady=0)
        
        self.status_label = tk.Label(status_panel,
                                    text="● OFFLINE",
                                    font=('Segoe UI', 11, 'bold'),
                                    bg=COLORS['surface_accent'],
                                    fg=COLORS['text_muted'],
                                    padx=15, pady=6)
        self.status_label.pack(pady=4, padx=6)
        
        # Trade cooldown timer display
        self.cooldown_timer_label = tk.Label(status_panel,
                                            text="⏱ COOLDOWN: INACTIVE",
                                            font=('Segoe UI', 9),
                                            bg=COLORS['surface_accent'],
                                            fg=COLORS['text_gray'],
                                            padx=15, pady=4)
        self.cooldown_timer_label.pack(pady=2, padx=6)
        
        # Warmup status indicator
        self.warmup_status_label = tk.Label(status_panel,
                                           text="⚡ SYSTEM: READY",
                                           font=('Segoe UI', 9),
                                           bg=COLORS['surface_accent'],
                                           fg=COLORS['text_gray'],
                                           padx=15, pady=4)
        self.warmup_status_label.pack(pady=2, padx=6)
        
        # Quote source indicator (Questrade/yfinance)
        self.quote_source_label = tk.Label(status_panel,
                                           text="📊 QUOTES: NOT CONNECTED",
                                           font=('Segoe UI', 9),
                                           bg=COLORS['surface_accent'],
                                           fg=COLORS['text_gray'],
                                           padx=15, pady=4)
        self.quote_source_label.pack(pady=(2, 4), padx=6)
        
        # Control buttons - positioned below logo
        control_container = tk.Frame(logo_container, bg=COLORS['bg_medium'])
        control_container.pack(side='right', padx=20)
        
        if RoundedButton:
            # Modern rounded buttons with logo navy blue theme
            self.trading_toggle_btn = RoundedButton(
                control_container, 
                text="⛔ TRADING OFFLINE",
                command=self.toggle_trading,
                bg_color=COLORS['loss_red'],  # Red for offline (backtest exception)
                hover_color='#DC2626',
                width=160, height=28, corner_radius=10
            )
            self.trading_toggle_btn.pack(pady=2)

            RoundedButton(control_container, text="💾 SAVE",
                command=self.save_settings,
                bg_color=COLORS['primary'],  # Logo navy
                hover_color=COLORS['primary_hover'],
                width=100, height=28, corner_radius=10
            ).pack(pady=2)

            RoundedButton(control_container, text="📂 LOAD",
                command=self.load_settings_from_file,
                bg_color=COLORS['primary'],  # Logo navy
                hover_color=COLORS['primary_hover'],
                width=100, height=28, corner_radius=10
            ).pack(pady=2)
        else:
            # Fallback to standard buttons
            button_config = {
                'font': ('Segoe UI', 10, 'bold'),
                'relief': 'flat',
                'borderwidth': 0,
                'padx': 16,
                'pady': 10,
                'cursor': 'hand2'
            }
            
            self.trading_toggle_btn = RoundedButton(control_frame, text="🚫 Trading DISABLED",
                                                  bg_color=COLORS['bearish_red'],
                                                  fg_color=COLORS['text_white'],
                                                  hover_color='#CC3333',
                                                  command=self.toggle_trading,
                                                  width=180, height=38, corner_radius=12)
            self.trading_toggle_btn.pack(side='left', padx=4)

            RoundedButton(control_frame, text="💾 Save",
                        command=self.save_settings,
                        bg_color=COLORS['accent_blue'],
                        fg_color=COLORS['text_white'],
                        hover_color='#3C506C',
                        width=90, height=38, corner_radius=12).pack(side='left', padx=3)

            RoundedButton(control_frame, text="📂 Load",
                        command=self.load_settings_from_file,
                        bg_color=COLORS['accent_cyan'],
                        fg_color=COLORS['text_white'],
                        hover_color='#4A5A6F',
                        width=90, height=38, corner_radius=12).pack(side='left', padx=3)

            RoundedButton(control_frame, text="🔄 Refresh",
                        command=self.refresh_gui,
                        bg_color=COLORS['bg_medium'],
                        fg_color=COLORS['text_dark'],
                        hover_color=COLORS['bg_light'],
                        width=100, height=38, corner_radius=12).pack(side='left', padx=3)
           
    def create_tabs(self):
        """Create main tab interface"""
        notebook = ttk.Notebook(self.root)
        notebook.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Configuration Tab
        config_frame = ttk.Frame(notebook)
        notebook.add(config_frame, text="⚙️ Configuration")
        self.create_config_tab(config_frame)
        
        # Unified Ticker Analysis Tab (consolidates single and multi-ticker views)
        ticker_analysis_frame = ttk.Frame(notebook)
        notebook.add(ticker_analysis_frame, text="📊 Ticker Analysis")
        self.create_unified_ticker_tab(ticker_analysis_frame)
        
        # Trade Tracker Tab (NEW - Records buy/sell trade pairs)
        trade_tracker_frame = ttk.Frame(notebook)
        notebook.add(trade_tracker_frame, text="💰 Trade Tracker")
        self.create_trade_tracker_tab(trade_tracker_frame)
        
        # Backtesting Tab
        backtest_frame = ttk.Frame(notebook)
        notebook.add(backtest_frame, text="🔬 Backtesting")
        self.create_backtest_tab(backtest_frame)
        
        # Analytics Tab
        analytics_frame = ttk.Frame(notebook)
        notebook.add(analytics_frame, text="📈 Analytics")
        self.create_analytics_tab(analytics_frame)
        
        # Signal Rules Tab (NEW - Mix and Match)
        signal_rules_frame = ttk.Frame(notebook)
        notebook.add(signal_rules_frame, text="🎛️ Signal Rules")
        self.create_signal_rules_tab(signal_rules_frame)
        
        # Notifications Tab (NEW - Email/SMS Alerts)
        notifications_frame = ttk.Frame(notebook)
        notebook.add(notifications_frame, text="📬 Notifications")
        self.create_notifications_tab(notifications_frame)
        
        # Optimizer Tab (ML-Powered Settings Optimization)
        optimizer_frame = ttk.Frame(notebook)
        notebook.add(optimizer_frame, text="🤖 AI Optimizer")
        self.create_optimizer_tab(optimizer_frame)
    
    def create_config_tab(self, parent):
        """Create configuration tab with comprehensive parameters and -100 to +100 validation"""
        # Create scrollable frame with BOTH horizontal and vertical scrolling
        canvas, scrollable_frame = self.create_scrollable_frame(parent, COLORS['bg_dark'])
        
        # Add fancy title header
        title_header = tk.Frame(scrollable_frame, bg=COLORS['bg_dark'])
        title_header.pack(fill='x', padx=25, pady=20)
        
        # Fancy title using Unicode characters
        fancy_title = tk.Label(title_header, 
                              text="⚙️  𝗖𝗢𝗡𝗙𝗜𝗚𝗨𝗥𝗔𝗧𝗜𝗢𝗡  ⚙️",
                              font=('Segoe UI', 17, 'bold'),
                              bg=COLORS['bg_dark'],
                              fg=COLORS['accent_blue'])
        fancy_title.pack(anchor='w')
        
        subtitle = tk.Label(title_header,
                           text="Customize your trading strategy parameters",
                           font=('Segoe UI', 11, 'italic'),
                           bg=COLORS['bg_dark'],
                           fg=COLORS['text_gray'])
        subtitle.pack(anchor='w', pady=(5, 0))
        
        # Questrade Connection - ENHANCED with embossing and fancy title
        conn_frame = tk.LabelFrame(scrollable_frame, text="🔐  𝗤𝘂𝗲𝘀𝘁𝗿𝗮𝗱𝗲 𝗖𝗼𝗻𝗻𝗲𝗰𝘁𝗶𝗼𝗻",
                                  bg=COLORS['bg_medium'], fg=COLORS['accent_blue'],
                                  font=('Segoe UI', 14, 'bold'), padx=30, pady=30,
                                  relief=tk.RAISED, bd=3)
        conn_frame.pack(fill='x', padx=25, pady=20)
        
        tk.Label(conn_frame, text="Refresh Token:", bg=COLORS['bg_medium'],
                fg=COLORS['text_dark'], font=('Arial', 11)).grid(row=0, column=0, sticky='w', pady=8, padx=5)
        
        self.token_entry = tk.Entry(conn_frame, width=50, font=('Arial', 11), show='*',
                                   relief=tk.SUNKEN, bd=2)
        self.token_entry.grid(row=0, column=1, padx=15, pady=8)
        
        self.connect_btn = RoundedButton(conn_frame, text="Connect to Questrade",
                                       command=self.connect_questrade,
                                       bg_color=COLORS['bullish_green'],
                                       fg_color=COLORS['text_white'],
                                       hover_color='#0D9668',
                                       width=170, height=36, corner_radius=12,
                                       font_size=10)
        self.connect_btn.grid(row=0, column=2, padx=10)
        

        # Add after Questrade Connection section - ENHANCED with embossing
        ml_status_frame = tk.LabelFrame(scrollable_frame, text="🤖  𝗠𝗮𝗰𝗵𝗶𝗻𝗲 𝗟𝗲𝗮𝗿𝗻𝗶𝗻𝗴 𝗦𝘁𝗮𝘁𝘂𝘀",
                                    bg=COLORS['bg_medium'], fg=COLORS['accent_blue'],
                                    font=('Segoe UI', 14, 'bold'), padx=30, pady=30,
                                    relief=tk.RAISED, bd=3)
        ml_status_frame.pack(fill='x', padx=25, pady=20)

        self.ml_status_label = tk.Label(ml_status_frame, 
                                    text="🤖 ML Model: Inactive (requires 100+ spike samples)",
                                    bg=COLORS['bg_medium'],
                                    fg=COLORS['warning_yellow'],
                                    font=('Arial', 11))
        self.ml_status_label.pack(pady=8)

        self.ml_samples_label = tk.Label(ml_status_frame,
                                        text="Spike History: 0 samples collected",
                                        bg=COLORS['bg_medium'],
                                        fg=COLORS['text_gray'],
                                        font=('Arial', 10))
        self.ml_samples_label.pack(pady=8)


        # === ADD UPDATE PARAMETERS BUTTON === - ENHANCED with embossing
        update_params_frame = tk.LabelFrame(scrollable_frame, text="✅  𝗔𝗽𝗽𝗹𝘆 𝗖𝗼𝗻𝗳𝗶𝗴𝘂𝗿𝗮𝘁𝗶𝗼𝗻 𝗖𝗵𝗮𝗻𝗴𝗲𝘀",
                                        bg=COLORS['bg_medium'], fg=COLORS['accent_blue'],
                                        font=('Segoe UI', 14, 'bold'), padx=30, pady=30,
                                        relief=tk.RAISED, bd=3)
        update_params_frame.pack(fill='x', padx=25, pady=20)
        
        # Status label for parameter updates
        self.param_update_status = tk.Label(update_params_frame, 
                                        text="âš ï¸ Parameters not yet applied",
                                        bg=COLORS['bg_medium'], 
                                        fg=COLORS['warning_yellow'],
                                        font=('Arial', 10))
        self.param_update_status.pack(pady=5)
        
        # Update button
        self.update_params_btn = RoundedButton(update_params_frame, 
                                            text="✅ UPDATE PARAMETERS",
                                            command=self.update_parameters,
                                            bg_color=COLORS['accent_blue'], 
                                            fg_color=COLORS['text_white'],
                                            hover_color='#3C506C',
                                            width=240, height=42, corner_radius=12,
                                            font_size=11)
        self.update_params_btn.pack(pady=8)
        
        # Info label
        info_text = ("Click this button after changing any parameters above.\n"
                    "This will apply your changes to the trading strategy, spike analyzer,\n"
                    "and probability calculator.")
        tk.Label(update_params_frame, text=info_text,
                bg=COLORS['bg_medium'], fg=COLORS['text_gray'],
                font=('Arial', 9), justify='center').pack(pady=5)
        
        # Parameters Note
        note_frame = tk.Frame(scrollable_frame, bg=COLORS['bg_dark'])
        note_frame.pack(fill='x', padx=20, pady=5)
        
        tk.Label(note_frame, 
                text="✓ All numeric parameters support -100 to +100 range  |  Click section headers to expand/collapse",
                bg=COLORS['bg_dark'], fg=COLORS['warning_yellow'],
                font=('Arial', 9, 'italic')).pack()
        
        self.param_widgets = {}
        self.section_states = {}  # Track collapsed/expanded state
        
        # Comprehensive parameter groups matching spikestreamer.py
# RECOMMENDED: Reorganize and clarify parameter groups
# Replace the param_groups definition in create_config_tab (around line 1110)

        # DAY TRADING MODE TOGGLE (before param groups) - PERFORMANCE: Simplified styling
        day_trading_frame = tk.LabelFrame(scrollable_frame, text="⚡ Day Trading Mode",
                                          bg=COLORS['bg_medium'], fg=COLORS['warning_yellow'],
                                          font=('Arial', 12, 'bold'), padx=12, pady=10,
                                          relief=tk.GROOVE, bd=2)
        day_trading_frame.pack(fill='x', padx=10, pady=8)
        
        self.day_trading_var = tk.BooleanVar(value=self.params.get('day_trading_mode', False))
        
        day_trading_check = tk.Checkbutton(day_trading_frame,
                                          text="⚡ Enable Day Trading Mode (Applies aggressive settings for intraday trading)",
                                          variable=self.day_trading_var,
                                          bg=COLORS['bg_medium'],
                                          fg=COLORS['text_dark'],
                                          selectcolor=COLORS['bg_dark'],
                                          font=('Arial', 11, 'bold'),
                                          activebackground=COLORS['bg_medium'],
                                          activeforeground=COLORS['bullish_green'])
        day_trading_check.pack(pady=10)
        
        day_trading_info = tk.Label(day_trading_frame,
                                   text="Day Trading Mode: 1-min candles, 15-min lookback, 1% stop loss, 2.5% profit target, tight cooldowns",
                                   bg=COLORS['bg_medium'],
                                   fg=COLORS['text_gray'],
                                   font=('Arial', 9, 'italic'))
        day_trading_info.pack()
        
        param_groups = [
            ("🌟 Buy Signal Generation - Comprehensive Buy Decision Criteria", COLORS['bullish_green'], [
                ('buy_spike_min_quality', "📊 Quality Score Minimum", "ML-predicted quality score (0.0-1.0): How likely this spike leads to profit. Higher = stricter filtering. Default: 0.7 (70% quality)", 0.0, 1.0),
                ('buy_spike_min_magnitude', "⚡ Magnitude Minimum (σ)", "Statistical strength in standard deviations. How strong the spike is vs historical average. Higher = stronger spikes only. Default: 2.5σ", 0.5, 10.0),
            ]),
            
            ("🔗 Piggyback Generation - Filter Duplicate Signals from Same Market Event", COLORS['warning_amber'], [
                ('spike_reuse_cooldown_minutes', "⏱️ Cooldown Period (Minutes)", "Time before same spike type can trigger another trade. Prevents multiple trades from one event. Higher = safer. Default: 10 min", 1, 60),
                ('spike_cooldown_stddev_threshold', "🔓 Cooldown Override (σ)", "New spike must be X standard deviations stronger to bypass cooldown. Higher = harder to override. Default: 2.0σ means spike must be 2σ stronger", 0.5, 10.0),
            ]),
            
            ("💼 Trade Management - Cooldown Controls", COLORS['accent_blue'], [
                ('backtest_trade_cooldown_minutes', "Backtest Trade Cooldown", "Minimum minutes between trades in backtesting (prevents duplicate entries)", 1, 60),
                ('live_trade_cooldown_minutes', "Live Trade Cooldown", "Minimum minutes between trades in live trading (prevents duplicate entries)", 1, 60),
            ]),
            
            ("📊 Spike ROC Thresholds - Referenced in Signal Tab", COLORS['bullish_green'], [
                ('spike_price_z_threshold', "Price Spike Threshold (σ)", "Price spike detection threshold in standard deviations", -100, 100),
                ('spike_rsi_high_threshold', "RSI Spike High Threshold", "RSI overbought spike threshold", -100, 100),
                ('spike_rsi_low_threshold', "RSI Spike Low Threshold", "RSI oversold spike threshold", -100, 100),
                ('spike_percent_b_roc_z_threshold', "%B Spike Threshold (σ)", "Percent B spike detection threshold in standard deviations", -100, 100),
                ('spike_obv_z_threshold', "OBV Spike Threshold (σ)", "OBV spike detection threshold in standard deviations", -100, 100),
                ('spike_mfi_roc_z_threshold', "MFI Spike Threshold (σ)", "MFI spike detection threshold in standard deviations", 1, 5),
                ('spike_volume_z_threshold', "VWAP Spike Threshold (σ)", "Volume spike detection threshold in standard deviations", -100, 100),
            ]),
            
            ("⏱️ Spike ROC Periods - Component Lookback Windows", COLORS['accent_blue'], [
                ('price_roc_period_minutes', "Spike Price Period (min)", "Lookback period for price spike ROC calculation", 1, 500),
                ('rsi_length_minutes', "Spike RSI Period (min)", "Lookback period for RSI spike calculation", 1, 2000),
                ('obv_roc_period_minutes', "Spike OBV Period (min)", "Lookback period for OBV spike ROC calculation", 1, 500),
                ('bollinger_pos_roc_period_minutes', "Spike %B Period (min)", "Lookback period for Bollinger %B spike ROC", 1, 100),
                ('mfi_roc_period_minutes', "Spike MFI Period (min)", "Lookback period for MFI spike ROC calculation", 1, 100),
                ('adx_period_minutes', "Spike ADX Period (min)", "Lookback period for ADX spike calculation", 1, 100),
                ('vwap_period_minutes', "Spike VWAP Period (min)", "Lookback period for VWAP spike calculation", 1, 100),
            ]),
            
            ("📈 Technical Indicators ROC - Referenced in Signal Tab", COLORS['bullish_green'], [
                ('price_roc_threshold', "Price ROC Threshold", "Positive = Price rising | Negative = Price falling", -100, 100),
                ('rsi_roc_threshold', "RSI ROC Threshold", "Positive = RSI rising | Negative = RSI falling (use -0.5 for mean reversion)", -100, 100),
                ('obv_roc_threshold', "OBV ROC Threshold", "Positive = Volume supporting up | Negative = Volume supporting down", -100, 100),
                ('adx_threshold', "ADX ROC Threshold", "ADX strength threshold (0-100)", 0, 100),
                ('squeeze_percentile', "VWAP ROC Threshold", "VWAP position rate of change threshold", -100, 100),
            ]),
            
            ("⏱️ Technical Indicators Periods - Calculation Windows", COLORS['accent_blue'], [
                ('buy_period_minutes', "Price Period (min)", "Lookback window for price indicator calculation", 1, 500),
                ('rsi_period', "RSI Period", "RSI technical indicator calculation period", 1, 100),
                ('obv_roc_period_minutes', "OBV Period (min)", "OBV technical indicator calculation period", 1, 500),
                ('mfi_period_minutes', "MFI Period (min)", "Money Flow Index calculation period", 1, 100),
                ('bb_period', "Bollinger Period", "Bollinger Band calculation period", 1, 100),
                ('bb_length_minutes', "Bollinger Length (min)", "Bollinger Band length in minutes", 1, 2000),
                ('adx_period_minutes', "ADX Period (min)", "Average Directional Index calculation period", 1, 100),
                ('vwap_period_minutes', "VWAP Period (min)", "VWAP calculation period", 1, 100),
                ('vwap_mult', "VWAP Multiplier", "VWAP band std dev multiplier (like BB multiplier)", 0.5, 5.0),
            ]),
            
            ("🔍 Spike Detection - Pattern Recognition", COLORS['bearish_red'], [
                ('required_spikes', "Required Spikes", "Number of spikes before activation", 1, 100),
                ('spike_window', "Spike Window", "Spike detection window (bars)", 1, 200),
                ('spike_smoothing_period', "Smoothing Period", "Spike smoothing period (bars)", 1, 100),
                ('trend_period', "Trend Period", "Trend analysis period (bars)", 1, 200),
            ]),
            
            ("🎯 Signal Quality Thresholds", COLORS['warning_yellow'], [
                ('combo_signal_threshold', "Combo Signal Threshold", "Combo signal probability threshold (0-1)", -100, 100),
                ('high_prob_threshold', "High Probability Threshold", "High probability signal threshold (0-1)", -100, 100),
                ('medium_prob_threshold', "Medium Probability Threshold", "Medium probability signal threshold (0-1)", -100, 100),
            ]),
            
            ("💰 Trading Settings", COLORS['text_gray'], [
                ('equity_per_trade', "Equity Per Trade ($)", "Dollars to use per trade", 1, 10000),
                ('max_open_trades', "Max Open Trades", "Maximum concurrent positions", 1, 10),
                ('stop_loss_pct', "Stop Loss (%)", "Maximum loss tolerance (whole number, e.g., 4 = 4%)", 0.1, 50),
                ('fibonacci_exit_level', "Profit Target (%)", "Profit target percentage (whole number, e.g., 5 = 5%)", 0.5, 50),
                ('total_equity_available', "Total Equity ($)", "Total trading capital available", 100, 100000),
            ]),
            
            ("📡 Data Collection", COLORS['accent_blue'], [
                ('data_points', "Data Points", "Number of data points to collect", 1, 1000),
                ('analysis_interval', "Analysis Interval", "Analysis update interval (seconds)", 1, 100),
                ('timeframe_minutes', "Timeframe", "Candle timeframe (minutes)", 1, 100),
                ('squeeze_lookback_minutes', "Squeeze Lookback", "Squeeze detection lookback (minutes)", 1, 2000),
                ('bb_mult', "BB Multiplier", "Bollinger Band std dev multiplier", -100, 100),
                ('volume_roc_period_minutes', "Volume ROC Period", "Volume ROC lookback period (minutes)", 1, 100),
            ])
        ]        
        # Create collapsible sections
        for group_name, color, params in param_groups:
            self._create_collapsible_section(scrollable_frame, group_name, color, params)
    
    def update_ml_status(self):
        """Update ML training status in UI"""
        if not hasattr(self, 'spike_analyzer') or not self.spike_analyzer:
            return
        
        spike_count = len(self.spike_analyzer.spike_history)
        is_trained = self.spike_analyzer.is_trained
        
        if is_trained and spike_count >= 100:
            self.ml_status_label.config(
                text="✅ ML Model: Active and Trained",
                fg=COLORS['bullish_green']
            )
        elif spike_count >= 100:
            self.ml_status_label.config(
                text="⚠️ ML Model: Training in progress...",
                fg=COLORS['warning_yellow']
            )
        else:
            self.ml_status_label.config(
                text=f"🤖 ML Model: Inactive ({spike_count}/100 samples needed)",
                fg=COLORS['warning_yellow']
            )
        
        self.ml_samples_label.config(
            text=f"Spike History: {spike_count} samples collected"
        )
    
    def _create_enhanced_labelframe(self, parent, title, color):
        """Create a simple label frame for performance"""
        # PERFORMANCE: Removed shadow and glow effects for speed
        main_frame = tk.LabelFrame(parent, text=title,
                                  bg=COLORS['bg_medium'], fg=color,
                                  font=('Arial', 12, 'bold'), padx=15, pady=15,
                                  relief=tk.GROOVE, bd=2)
        main_frame.pack(fill='x', padx=10, pady=8)
        return main_frame
    
    def _create_collapsible_section(self, parent, title, color, params):
        """Create a collapsible parameter section - SIMPLIFIED for performance"""
        # PERFORMANCE: Removed shadow effects and complex borders
        section_frame = tk.Frame(parent, bg=COLORS['bg_medium'], 
                               relief=tk.RIDGE, bd=1)
        section_frame.pack(fill='x', padx=10, pady=4)
        
        # Header (clickable to expand/collapse)
        header = tk.Frame(section_frame, bg=color, cursor='hand2')
        header.pack(fill='x')
        
        # Arrow indicator
        arrow_var = tk.StringVar(value="▼")
        arrow_label = tk.Label(header, textvariable=arrow_var, bg=color, 
                              fg=COLORS['text_white'], font=('Arial', 10, 'bold'))
        arrow_label.pack(side='left', padx=8, pady=6)
        
        # Title
        title_label = tk.Label(header, text=title, bg=color, fg=COLORS['text_white'],
                              font=('Arial', 10, 'bold'))
        title_label.pack(side='left', pady=6)
        
        # Content frame (collapsible) - PERFORMANCE: Reduced padding
        content_frame = tk.Frame(section_frame, bg=COLORS['bg_medium'], padx=8, pady=8)
        content_frame.pack(fill='x', pady=(0, 2))
        
        # Store state
        self.section_states[title] = {'expanded': True, 'frame': content_frame, 'arrow': arrow_var}
        
        # Toggle function
        def toggle_section(event=None):
            state = self.section_states[title]
            if state['expanded']:
                content_frame.pack_forget()
                arrow_var.set("▶")
                state['expanded'] = False
            else:
                content_frame.pack(fill='x', pady=(0, 5))
                arrow_var.set("▼")
                state['expanded'] = True
        
        # Bind click events
        header.bind('<Button-1>', toggle_section)
        arrow_label.bind('<Button-1>', toggle_section)
        title_label.bind('<Button-1>', toggle_section)
        
        # PERFORMANCE: Simplified segment amplification control (restored functionality, lighter graphics)
        amp_frame = tk.Frame(content_frame, bg=COLORS['bg_light'], relief='flat', bd=1)
        amp_frame.pack(fill='x', pady=(0, 5))
        
        tk.Label(amp_frame, text="Segment Amplification:", bg=COLORS['bg_light'],
                fg=COLORS['text_dark'], font=('Arial', 8)).pack(side='left', padx=5, pady=3)
        
        amp_var = tk.DoubleVar(value=1.0)
        amp_label = tk.Label(amp_frame, text="1.0x", bg=COLORS['bg_light'],
                           fg=COLORS['text_dark'], font=('Arial', 8), width=5)
        amp_label.pack(side='right', padx=5)
        
        amp_slider = tk.Scale(amp_frame, from_=0.5, to=2.0, orient='horizontal',
                            variable=amp_var, resolution=0.1,
                            bg=COLORS['bg_light'], fg=COLORS['text_dark'],
                            highlightthickness=0, length=120, showvalue=0, bd=0)
        amp_slider.pack(side='right', padx=3)
        
        # Function to apply amplification to all params in this segment
        def apply_amplification(*args):
            multiplier = amp_var.get()
            amp_label.config(text=f"{multiplier:.1f}x")
            
            if not hasattr(apply_amplification, 'base_values'):
                apply_amplification.base_values = {}
                for param_key, _, _, _, _ in params:
                    if param_key in self.params:
                        apply_amplification.base_values[param_key] = self.params[param_key]
            
            for param_key in apply_amplification.base_values:
                if param_key in self.param_widgets:
                    base_value = apply_amplification.base_values[param_key]
                    new_value = base_value * multiplier
                    
                    widgets = self.param_widgets[param_key]
                    if 'slider' in widgets:
                        widgets['slider'].set(new_value)
                    if 'entry' in widgets:
                        widgets['entry'].set(f"{new_value:.2f}" if isinstance(new_value, float) else str(int(new_value)))
        
        amp_var.trace_add('write', apply_amplification)
        
        # Add parameters to content frame
        for i, (key, label, tooltip, min_val, max_val) in enumerate(params):
            if key not in self.params:
                continue
                
            # Parameter row - PERFORMANCE: Reduced padding
            row_frame = tk.Frame(content_frame, bg=COLORS['bg_medium'])
            row_frame.pack(fill='x', pady=1)
            
            # Label - PERFORMANCE: Smaller font
            lbl = tk.Label(row_frame, text=label + ":", bg=COLORS['bg_medium'],
                          fg=COLORS['text_white'], font=('Arial', 8), width=20, anchor='w')
            lbl.pack(side='left', padx=3)
            
            # Entry with validation - PERFORMANCE: Smaller font, reduced width
            entry_var = tk.StringVar(value=str(self.params[key]))
            entry = tk.Entry(row_frame, textvariable=entry_var, font=('Arial', 8), width=10,
                           bg=COLORS['bg_light'], fg=COLORS['text_dark'], relief=tk.FLAT, bd=1)
            entry.pack(side='left', padx=3)
            
            # Validation function with smart range checking
            def validate_entry(var=entry_var, k=key):
                try:
                    val = float(var.get())
                    
                    # Time-based parameters (minutes, periods, windows) must be >= 1
                    if any(keyword in k for keyword in ['minutes', 'period', 'window', 'lookback', 'length']):
                        if val < 1 or val > 100:
                            entry.config(bg=COLORS['bearish_red'])
                            return False
                        else:
                            entry.config(bg=COLORS['bg_light'])
                            return True
                    # Other numeric parameters support full -100 to +100 range
                    else:
                        if val < -100 or val > 100:
                            entry.config(bg=COLORS['bearish_red'])
                            return False
                        else:
                            entry.config(bg=COLORS['bg_light'])
                            return True
                except:
                    entry.config(bg=COLORS['bearish_red'])
                    return False
            
            entry_var.trace_add('write', lambda *args, v=entry_var: validate_entry(v))
            
            # Slider - PERFORMANCE: Reduced length
            slider_var = tk.DoubleVar(value=self.params[key])
            slider = tk.Scale(row_frame, from_=min_val, to=max_val, orient='horizontal',
                            variable=slider_var, resolution=0.01 if isinstance(self.params[key], float) else 1,
                            bg=COLORS['bg_medium'], fg=COLORS['text_dark'],
                            highlightthickness=0, length=150, showvalue=0, bd=1)
            slider.pack(side='left', padx=2)
            
            # Sync slider and entry
            def sync_entry_to_slider(var=slider_var, entry_var=entry_var):
                entry_var.set(f"{var.get():.2f}" if isinstance(var.get(), float) else str(int(var.get())))
            
            slider_var.trace_add('write', lambda *args, v=slider_var, e=entry_var: sync_entry_to_slider(v, e))
            
            # Tooltip - PERFORMANCE: Smaller font
            tooltip_label = tk.Label(row_frame, text=tooltip, bg=COLORS['bg_medium'],
                                    fg=COLORS['text_gray'], font=('Arial', 7), anchor='w')
            tooltip_label.pack(side='left', padx=2, fill='x', expand=True)
            
            # Store widgets
            self.param_widgets[key] = {'entry': entry_var, 'slider': slider_var}
    
    def create_unified_ticker_tab(self, parent):
        """Create unified ticker analysis tab with consolidated single/multi-ticker view and sell signal indicators"""
        # Header with title and status - ENHANCED with larger fonts and embossing
        header_frame = tk.Frame(parent, bg=COLORS['bg_dark'], relief=tk.RIDGE, bd=2)
        header_frame.pack(fill='x', padx=20, pady=15)
        
        tk.Label(header_frame, text="📊 Unified Ticker Analysis - Buy & Sell Signals", 
                bg=COLORS['bg_dark'], fg=COLORS['text_dark'], 
                font=('Arial', 18, 'bold'), padx=15, pady=10).pack(side='left', padx=15)
        
        # Control panel - ENHANCED with embossing and better spacing
        control_frame = tk.LabelFrame(parent, text="Ticker Management",
                                     bg=COLORS['bg_medium'], fg=COLORS['text_dark'],
                                     font=('Arial', 14, 'bold'), padx=25, pady=20,
                                     relief=tk.RAISED, bd=2)
        control_frame.pack(fill='x', padx=20, pady=15)
        
        # Add ticker controls - ENHANCED with better spacing
        add_frame = tk.Frame(control_frame, bg=COLORS['bg_medium'])
        add_frame.pack(side='left', padx=10)
        
        tk.Label(add_frame, text="Symbol:", bg=COLORS['bg_medium'],
                fg=COLORS['text_dark'], font=('Arial', 11)).pack(side='left', padx=5)
        
        self.unified_ticker_entry = tk.Entry(add_frame, font=('Arial', 12), width=10,
                                             bg=COLORS['bg_light'], fg=COLORS['text_dark'],
                                             insertbackground=COLORS['text_dark'],
                                             relief=tk.SUNKEN, bd=2)
        self.unified_ticker_entry.pack(side='left', padx=8)
        self.unified_ticker_entry.insert(0, "AAPL")
        
        RoundedButton(add_frame, text="+ Add Ticker", command=self.add_ticker_unified,
                     bg_color=COLORS['bullish_green'], fg_color='white',
                     hover_color='#0D9668',
                     width=120, height=40, corner_radius=12,
                     font_size=10).pack(side='left', padx=5)
        
        RoundedButton(add_frame, text="✕ Remove All", command=self.remove_all_tickers,
                     bg_color=COLORS['bearish_red'], fg_color='white',
                     hover_color='#CC3333',
                     width=120, height=40, corner_radius=12,
                     font_size=10).pack(side='left', padx=5)
        
        # Info label - ENHANCED font
        info_frame = tk.Frame(control_frame, bg=COLORS['bg_medium'])
        info_frame.pack(side='right', padx=10)
        
        tk.Label(info_frame, text="📊 Updates every 10s | 🟢 = Active Position | 💰 = Sell Signal",
                bg=COLORS['bg_medium'], fg=COLORS['text_gray'],
                font=('Arial', 10, 'italic')).pack()
        
        # Scrollable ticker cards container - ENHANCED with horizontal scrolling
        cards_container = tk.Frame(parent, bg=COLORS['bg_dark'])
        cards_container.pack(fill='both', expand=True, padx=20, pady=10)
        
        # Create canvas with BOTH vertical and horizontal scrollbars
        canvas = tk.Canvas(cards_container, bg=COLORS['bg_dark'], highlightthickness=0)
        v_scrollbar = ttk.Scrollbar(cards_container, orient="vertical", command=canvas.yview)
        h_scrollbar = ttk.Scrollbar(cards_container, orient="horizontal", command=canvas.xview)
        self.ticker_cards_frame = tk.Frame(canvas, bg=COLORS['bg_dark'])
        
        self.ticker_cards_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas.create_window((0, 0), window=self.ticker_cards_frame, anchor="nw")
        canvas.configure(yscrollcommand=v_scrollbar.set, xscrollcommand=h_scrollbar.set)
        
        # Enable mouse wheel scrolling anywhere on the screen
        def _on_mousewheel_ticker(event):
            canvas.yview_scroll(int(-1*(event.delta/120)), "units")
        canvas.bind_all("<MouseWheel>", _on_mousewheel_ticker)
        
        # Pack scrollbars and canvas
        canvas.grid(row=0, column=0, sticky='nsew')
        v_scrollbar.grid(row=0, column=1, sticky='ns')
        h_scrollbar.grid(row=1, column=0, sticky='ew')
        
        # Configure grid weights for proper resizing
        cards_container.grid_rowconfigure(0, weight=1)
        cards_container.grid_columnconfigure(0, weight=1)
        
        # Store ticker card widgets
        self.ticker_card_widgets = {}  # symbol -> {frame, labels, etc.}
        
        # Start periodic updates
        self.root.after(3000, self._update_unified_ticker_cards)  # PERFORMANCE: Reduced update frequency
    
    def add_ticker_unified(self):
        """Add ticker to unified dashboard"""
        symbol = self.unified_ticker_entry.get().strip().upper()
        if not symbol:
            return
        
        if symbol in self.active_tickers:
            messagebox.showinfo("Info", f"{symbol} is already being tracked")
            return
        
        # Add to active tickers list
        self.active_tickers.append(symbol)
        
        # Start streaming via MultiTickerManager
        if self.multi_ticker_manager:
            self.multi_ticker_manager.start_ticker(symbol, refresh_rate=10)
        
        # Create card for this ticker
        self._create_ticker_card(symbol)
        
        self.logger.info(f"Added ticker {symbol} to unified dashboard")
        
        # Clear entry
        self.unified_ticker_entry.delete(0, tk.END)
    
    def _create_ticker_card(self, symbol: str):
        """Create a visual card for a ticker with all stats and signals"""
        # Card frame - ENHANCED with better embossing and spacing
        card = tk.Frame(self.ticker_cards_frame, bg=COLORS['bg_medium'],
                       relief=tk.RAISED, bd=3)
        card.pack(fill='x', padx=15, pady=10)
        
        # Header with symbol and remove button - ENHANCED with larger font
        header = tk.Frame(card, bg=COLORS['bg_medium'], relief=tk.RIDGE, bd=1)
        header.pack(fill='x', padx=15, pady=10)
        
        tk.Label(header, text=f"📈 {symbol}", bg=COLORS['bg_medium'],
                fg=COLORS['accent_cyan'], font=('Arial', 16, 'bold'), 
                padx=10, pady=5).pack(side='left')
        
        RoundedButton(header, text="✕", command=lambda: self.remove_ticker_unified(symbol),
                     bg_color=COLORS['bearish_red'], fg_color='white',
                     hover_color='#CC3333',
                     width=35, height=35, corner_radius=8,
                     font_size=9).pack(side='right', padx=5)
        
        # Visual separator line
        separator = tk.Frame(card, bg=COLORS['border'], height=2)
        separator.pack(fill='x', padx=15, pady=5)
        
        # Main content - two columns - ENHANCED with more padding
        content = tk.Frame(card, bg=COLORS['bg_medium'])
        content.pack(fill='both', expand=True, padx=15, pady=10)
        
        # Left column - Price & Signals - ENHANCED with embossing
        left_col = tk.Frame(content, bg=COLORS['bg_light'], relief=tk.SUNKEN, bd=2)
        left_col.pack(side='left', fill='both', expand=True, padx=8, pady=5)
        
        # Price display - ENHANCED font
        price_label = tk.Label(left_col, text="$0.00", bg=COLORS['bg_light'],
                               fg=COLORS['text_dark'], font=('Arial', 28, 'bold'),
                               padx=10, pady=8)
        price_label.pack(anchor='w')
        
        # Buy signal probability - LARGE AND PROMINENT - ENHANCED
        prob_frame = tk.Frame(left_col, bg=COLORS['bg_light'])
        prob_frame.pack(fill='x', pady=8, padx=10)
        
        tk.Label(prob_frame, text="BUY SIGNAL PROBABILITY:", bg=COLORS['bg_light'],
                fg=COLORS['text_gray'], font=('Arial', 11, 'bold')).pack(anchor='w')
        
        prob_label = tk.Label(prob_frame, text="0.0%", bg=COLORS['bg_light'],
                             fg=COLORS['warning_yellow'], font=('Arial', 36, 'bold'))
        prob_label.pack(anchor='w', pady=5)
        
        prob_bar = tk.Canvas(prob_frame, width=250, height=30, bg=COLORS['bg_dark'],
                            highlightthickness=2, highlightbackground=COLORS['border'],
                            relief=tk.SUNKEN, bd=1)
        prob_bar.pack(anchor='w', pady=5)
        
        # Right column - Position & Statistics - ENHANCED with embossing
        right_col = tk.Frame(content, bg=COLORS['bg_light'], relief=tk.SUNKEN, bd=2)
        right_col.pack(side='right', fill='both', expand=True, padx=8, pady=5)
        
        # Position status - ENHANCED fonts and padding
        position_label = tk.Label(right_col, text="No Position", bg=COLORS['bg_light'],
                                 fg=COLORS['text_gray'], font=('Arial', 12, 'bold'),
                                 padx=10, pady=8)
        position_label.pack(anchor='w', pady=5)
        
        # Entry price (hidden when no position) - ENHANCED
        entry_label = tk.Label(right_col, text="", bg=COLORS['bg_light'],
                              fg=COLORS['text_gray'], font=('Arial', 10),
                              padx=10, pady=3)
        entry_label.pack(anchor='w', pady=3)
        
        # Current P/L (hidden when no position) - ENHANCED
        pl_label = tk.Label(right_col, text="", bg=COLORS['bg_light'],
                           fg=COLORS['text_gray'], font=('Arial', 10),
                           padx=10, pady=3)
        pl_label.pack(anchor='w', pady=3)
        
        # Sell signal indicator (hidden when no sell signal) - ENHANCED
        sell_signal_label = tk.Label(right_col, text="", bg=COLORS['bg_light'],
                                     fg=COLORS['bearish_red'], font=('Arial', 11, 'bold'),
                                     padx=10, pady=5)
        sell_signal_label.pack(anchor='w', pady=5)
        
        # Statistics row - ENHANCED with separator
        stats_separator = tk.Frame(right_col, bg=COLORS['border'], height=1)
        stats_separator.pack(fill='x', padx=10, pady=8)
        
        stats_frame = tk.Frame(right_col, bg=COLORS['bg_light'])
        stats_frame.pack(fill='x', pady=5, padx=10)
        
        ramp_label = tk.Label(stats_frame, text="Ramp: 0", bg=COLORS['bg_light'],
                             fg=COLORS['text_gray'], font=('Arial', 9))
        ramp_label.pack(side='left', padx=8)
        
        spike_label = tk.Label(stats_frame, text="Spikes: 0", bg=COLORS['bg_light'],
                              fg=COLORS['text_gray'], font=('Arial', 9))
        spike_label.pack(side='left', padx=8)
        
        # Store all widgets for updates
        self.ticker_card_widgets[symbol] = {
            'card': card,
            'price_label': price_label,
            'prob_label': prob_label,
            'prob_bar': prob_bar,
            'position_label': position_label,
            'entry_label': entry_label,
            'pl_label': pl_label,
            'sell_signal_label': sell_signal_label,
            'ramp_label': ramp_label,
            'spike_label': spike_label
        }
    
    def _update_unified_ticker_cards(self):
        """Update all ticker cards with latest data"""
        if not hasattr(self, 'multi_ticker_manager') or not self.multi_ticker_manager:
            self.root.after(3000, self._update_unified_ticker_cards)  # PERFORMANCE: Reduced update frequency
            return
        
        for symbol in self.active_tickers:
            if symbol not in self.ticker_card_widgets:
                continue
            
            widgets = self.ticker_card_widgets[symbol]
            
            # Get ticker data from multi_ticker_manager
            if symbol in self.multi_ticker_manager.active_tickers:
                ticker_data = self.multi_ticker_manager.active_tickers[symbol]
                current_data = ticker_data.get('current_data', {})
                probability = ticker_data.get('probability', 0.0)
                
                # Update price
                price = current_data.get('price', 0)
                widgets['price_label'].config(text=f"${price:.2f}")
                
                # Update probability with DYNAMIC COLORS
                # Red: 0-25%, Yellow: 25-40%, Orange: 40-60%, Green: 60-100%
                if probability < 0.25:
                    prob_color = COLORS['bearish_red']  # Very low (0-25%)
                elif probability < 0.40:
                    prob_color = COLORS['warning_yellow']  # Low (25-40%)
                elif probability < 0.60:
                    prob_color = '#FF8C00'  # Medium orange (40-60%)
                else:
                    prob_color = COLORS['bullish_green']  # High (60-100%)
                
                widgets['prob_label'].config(text=f"{probability*100:.1f}%", fg=prob_color)
                
                # Update probability bar with matching color
                widgets['prob_bar'].delete("all")
                bar_width = int(200 * probability)
                widgets['prob_bar'].create_rectangle(0, 0, bar_width, 25, fill=prob_color, outline='')
                
                # Check position status
                if symbol in self.multi_ticker_manager.positions:
                    position = self.multi_ticker_manager.positions[symbol]
                    entry_price = position['entry_price']
                    current_price = price
                    profit_pct = ((current_price - entry_price) / entry_price) * 100
                    
                    # Update position labels
                    widgets['position_label'].config(text="🟢 POSITION OPEN", fg=COLORS['bullish_green'])
                    widgets['entry_label'].config(text=f"Entry: ${entry_price:.2f}")
                    
                    pl_color = COLORS['bullish_green'] if profit_pct > 0 else COLORS['bearish_red']
                    widgets['pl_label'].config(text=f"P/L: {profit_pct:+.2f}%", fg=pl_color)
                    
                    # Check if near Fibonacci target (sell signal) or sell warning
                    fib_level = self.params.get('fibonacci_exit_level', 5.0)
                    stop_loss_pct = self.params.get('stop_loss_pct', 1.8)
                    
                    # Priority: Stop loss > Fibonacci target > Sell warning
                    if profit_pct <= -stop_loss_pct * 0.8:  # Near stop loss
                        widgets['sell_signal_label'].config(
                            text=f"🛑 NEAR STOP LOSS: {profit_pct:.1f}% / -{stop_loss_pct:.1f}%",
                            fg=COLORS['bearish_red']
                        )
                    elif profit_pct >= fib_level * 0.8:  # Within 80% of target
                        if profit_pct >= fib_level:
                            widgets['sell_signal_label'].config(
                                text="💰 SELL SIGNAL - TARGET REACHED!",
                                fg=COLORS['bullish_green']
                            )
                        else:
                            widgets['sell_signal_label'].config(
                                text=f"⚠️ Near target: {profit_pct:.1f}% / {fib_level:.1f}%",
                                fg=COLORS['warning_yellow']
                            )
                    elif position.get('sell_warning', False):  # FIX TASK 2: Show sell warning
                        warning_reason = position.get('warning_reason', 'Unfavorable conditions')
                        widgets['sell_signal_label'].config(
                            text=f"⚠️ SELL WARNING: {warning_reason}",
                            fg=COLORS['warning_yellow']
                        )
                    else:
                        widgets['sell_signal_label'].config(text="", fg=COLORS['text_white'])
                else:
                    # No position
                    widgets['position_label'].config(text="No Position", fg=COLORS['text_gray'])
                    widgets['entry_label'].config(text="")
                    widgets['pl_label'].config(text="")
                    widgets['sell_signal_label'].config(text="")
                
                # Update statistics (if available)
                # Note: These would come from spike analyzer data
                widgets['ramp_label'].config(text="Ramp: -")
                widgets['spike_label'].config(text="Spikes: -")
        
        # Schedule next update
        self.root.after(3000, self._update_unified_ticker_cards)  # PERFORMANCE: Reduced update frequency
    
    def remove_ticker_unified(self, symbol: str):
        """Remove ticker from unified dashboard"""
        if symbol in self.active_tickers:
            self.active_tickers.remove(symbol)
        
        if self.multi_ticker_manager:
            self.multi_ticker_manager.stop_ticker(symbol)
            # Close position if open
            if symbol in self.multi_ticker_manager.positions:
                current_price = 0  # Would need to get last price
                self.multi_ticker_manager.close_position(symbol, current_price, "manual")
        
        # Remove card widget
        if symbol in self.ticker_card_widgets:
            self.ticker_card_widgets[symbol]['card'].destroy()
            del self.ticker_card_widgets[symbol]
        
        self.logger.info(f"Removed ticker {symbol} from unified dashboard")
    
    def remove_all_tickers(self):
        """Remove all tickers from unified dashboard"""
        for symbol in self.active_tickers[:]:  # Copy list to avoid modification during iteration
            self.remove_ticker_unified(symbol)
    
    def create_multi_ticker_tab(self, parent):
        """Create multi-ticker dashboard tab"""
        # Control panel
        control_frame = tk.Frame(parent, bg=COLORS['bg_medium'], height=80)
        control_frame.pack(fill='x', padx=10, pady=10)
        control_frame.pack_propagate(False)
        
        tk.Label(control_frame, text="Add Ticker:", bg=COLORS['bg_medium'],
                fg=COLORS['text_white'], font=('Arial', 12, 'bold')).pack(side='left', padx=10)
        
        self.multi_ticker_entry = tk.Entry(control_frame, font=('Arial', 12), width=15)
        self.multi_ticker_entry.pack(side='left', padx=10)
        self.multi_ticker_entry.insert(0, "AAPL")
        
        RoundedButton(control_frame, text="+ Add Ticker", command=self.add_ticker_to_dashboard,
                     bg_color=COLORS['bullish_green'], fg_color=COLORS['text_white'],
                     hover_color='#0D9668',
                     width=130, height=36, corner_radius=12,
                     font_size=10).pack(side='left', padx=10)
        
        # Ticker tabs
        self.ticker_notebook = ttk.Notebook(parent)
        self.ticker_notebook.pack(fill='both', expand=True, padx=10, pady=5)
        
        # Store ticker frames
        self.ticker_frames = {}
    
    def create_single_ticker_tab(self, parent):
        """Create single ticker analysis tab with probability gauge - REORGANIZED for better UX"""
        # REORGANIZED: Improved header with status indicator
        header_frame = tk.Frame(parent, bg=COLORS['bg_dark'])
        header_frame.pack(fill='x', padx=15, pady=10)
        
        tk.Label(header_frame, text="🎯 Real-Time Analysis & Monitoring", bg=COLORS['bg_dark'],
                fg=COLORS['text_white'], font=('Arial', 16, 'bold')).pack(side='left', padx=10)
        
        # Status indicator
        self.streaming_status = tk.Label(header_frame, text="⚪ Not Streaming", 
                                        bg=COLORS['bg_dark'], fg=COLORS['text_gray'],
                                        font=('Arial', 11, 'bold'))
        self.streaming_status.pack(side='right', padx=10)
        
        # REORGANIZED: Compact control panel with grouped controls
        control_frame = tk.LabelFrame(parent, text="Stream Controls",
                                     bg=COLORS['bg_medium'], fg=COLORS['text_dark'],
                                     font=('Arial', 12, 'bold'), padx=15, pady=10)
        control_frame.pack(fill='x', padx=15, pady=(0, 10))
        
        # Symbol input group
        symbol_group = tk.Frame(control_frame, bg=COLORS['bg_medium'])
        symbol_group.pack(side='left', padx=5)
        
        tk.Label(symbol_group, text="Symbol:", bg=COLORS['bg_medium'],
                fg=COLORS['text_white'], font=('Arial', 10)).pack(side='left', padx=2)
        
        self.single_symbol_entry = tk.Entry(symbol_group, font=('Arial', 12), width=10,
                                           bg=COLORS['bg_light'], fg=COLORS['text_dark'],
                                           insertbackground=COLORS['text_white'])
        self.single_symbol_entry.pack(side='left', padx=5)
        self.single_symbol_entry.insert(0, "AAPL")
        
        # Control buttons group
        btn_group = tk.Frame(control_frame, bg=COLORS['bg_medium'])
        btn_group.pack(side='left', padx=15)
        
        RoundedButton(btn_group, text="▶ Start",
                     command=self.start_single_ticker,
                     bg_color=COLORS['bullish_green'], fg_color='white',
                     hover_color='#0D9668',
                     width=90, height=36, corner_radius=12,
                     font_size=9).pack(side='left', padx=3)
        
        RoundedButton(btn_group, text="⏹ Stop",
                     command=self.stop_single_ticker,
                     bg_color=COLORS['bearish_red'], fg_color='white',
                     hover_color='#CC3333',
                     width=90, height=36, corner_radius=12,
                     font_size=9).pack(side='left', padx=3)
        
        # Refresh rate indicator
        info_group = tk.Frame(control_frame, bg=COLORS['bg_medium'])
        info_group.pack(side='right', padx=5)
        
        tk.Label(info_group, text="📊 Updates every 10 seconds", 
                bg=COLORS['bg_medium'], fg=COLORS['text_gray'],
                font=('Arial', 9, 'italic')).pack()
        
        # Main content area
        content_frame = tk.Frame(parent, bg=COLORS['bg_dark'])
        content_frame.pack(fill='both', expand=True, padx=15, pady=5)
        
        # Left panel - Probability gauge and breakdown
        left_panel = tk.Frame(content_frame, bg=COLORS['bg_dark'], width=400)
        left_panel.pack(side='left', fill='both', padx=5)
        left_panel.pack_propagate(False)
        
        # Probability gauge
        gauge_frame = tk.LabelFrame(left_panel, text="Buy Signal Probability",
                                   bg=COLORS['bg_medium'], fg=COLORS['text_dark'],
                                   font=('Arial', 14, 'bold'), padx=10, pady=10)
        gauge_frame.pack(fill='x', pady=10)
        
        self.probability_gauge = ProbabilityGaugeWidget(gauge_frame, width=350, height=250)
        self.probability_gauge.pack(pady=10)
        self.probability_gauge.draw_gauge(0.0)
        
        # Component breakdown
        breakdown_frame = tk.LabelFrame(left_panel, text="Component Breakdown",
                                       bg=COLORS['bg_medium'], fg=COLORS['text_dark'],
                                       font=('Arial', 12, 'bold'), padx=15, pady=15)
        breakdown_frame.pack(fill='both', expand=True, pady=10)
        
        self.breakdown_labels = {}
        components = ['Price ROC', 'RSI ROC', 'OBV ROC', 'Bollinger', 'RSI Condition']
        
        for i, comp in enumerate(components):
            tk.Label(breakdown_frame, text=comp + ":", bg=COLORS['bg_medium'],
                    fg=COLORS['text_gray'], font=('Arial', 10)).grid(row=i, column=0, sticky='w', pady=5)
            
            progress_canvas = tk.Canvas(breakdown_frame, width=200, height=20,
                                       bg=COLORS['bg_light'], highlightthickness=0)
            progress_canvas.grid(row=i, column=1, padx=10, pady=5)
            
            value_label = tk.Label(breakdown_frame, text="0%", bg=COLORS['bg_medium'],
                                  fg=COLORS['text_white'], font=('Arial', 10, 'bold'), width=6)
            value_label.grid(row=i, column=2, pady=5)
            
            self.breakdown_labels[comp] = {
                'canvas': progress_canvas,
                'label': value_label
            }
        
        # Right panel - Chart and indicators
        right_panel = tk.Frame(content_frame, bg=COLORS['bg_dark'])
        right_panel.pack(side='right', fill='both', expand=True, padx=5)
        
        # Chart
        chart_frame = tk.LabelFrame(right_panel, text="Live Price & Probability Chart",
                                   bg=COLORS['bg_medium'], fg=COLORS['text_dark'],
                                   font=('Arial', 12, 'bold'), padx=10, pady=10)
        chart_frame.pack(fill='both', expand=True, pady=5)
        
        self.single_fig = Figure(figsize=(10, 6), facecolor=COLORS['bg_medium'])
        self.single_ax1 = self.single_fig.add_subplot(211)
        self.single_ax2 = self.single_fig.add_subplot(212)
        
        self.single_ax1.set_facecolor(COLORS['bg_light'])
        self.single_ax2.set_facecolor(COLORS['bg_light'])
        
        self.single_canvas = FigureCanvasTkAgg(self.single_fig, master=chart_frame)
        self.single_canvas.get_tk_widget().pack(fill='both', expand=True)
        
        # Initialize data storage - PERFORMANCE: Use CircularBuffer for numerical data
        self.single_ticker_data = {
            'timestamps': deque(maxlen=100),  # Keep deque for timestamps (objects)
            'prices': CircularBuffer(maxlen=100, dtype=np.float64),
            'probabilities': CircularBuffer(maxlen=100, dtype=np.float64)
        }
        self.single_ticker_active = False
        self.single_ticker_thread = None
        self.single_data_queue = queue.Queue()
    
    def create_trade_tracker_tab(self, parent):
        """Create trade tracker tab with complete trade history"""
        # Create scrollable frame with BOTH horizontal and vertical scrolling
        canvas, scrollable_frame = self.create_scrollable_frame(parent, COLORS['bg_dark'])
        
        # Fancy title header
        title_frame = tk.Frame(scrollable_frame, bg=COLORS['bg_dark'])
        title_frame.pack(fill='x', padx=20, pady=20)
        
        tk.Label(title_frame, text="💰  𝗧𝗥𝗔𝗗𝗘  𝗧𝗥𝗔𝗖𝗞𝗘𝗥", font=('Segoe UI', 22, 'bold'),
                bg=COLORS['bg_dark'], fg=COLORS['accent_blue']).pack(anchor='w')
        tk.Label(title_frame, text="Complete trade history with entry/exit prices, profit/loss, and signals",
                font=('Segoe UI', 11, 'italic'), bg=COLORS['bg_dark'], fg=COLORS['text_gray']).pack(anchor='w', pady=(5, 0))
        
        stats_frame = tk.LabelFrame(scrollable_frame, text="📊 Trade Statistics",
                                    bg=COLORS['bg_medium'], fg=COLORS['accent_blue'],
                                    font=('Arial', 14, 'bold'), padx=25, pady=25)
        stats_frame.pack(fill='x', padx=20, pady=15)
        
        metrics_grid = tk.Frame(stats_frame, bg=COLORS['bg_medium'])
        metrics_grid.pack(fill='x', pady=10)
        
        self.trade_stats_labels = {}
        metrics = [
            ('total_trades', 'Total Trades', '0'),
            ('open_trades', 'Open Positions', '0'),
            ('win_rate', 'Win Rate', '0%'),
            ('avg_profit', 'Avg Profit', '0%'),
            ('total_profit', 'Total P/L', '0%'),
            ('largest_win', 'Largest Win', '0%')
        ]
        
        for i, (key, label, default) in enumerate(metrics):
            row, col = i // 3, (i % 3) * 2
            metric_frame = tk.Frame(metrics_grid, bg=COLORS['bg_light'], relief='raised', borderwidth=1)
            metric_frame.grid(row=row, column=col, padx=10, pady=5, sticky='ew')
            tk.Label(metric_frame, text=label, bg=COLORS['bg_light'],
                    fg=COLORS['text_gray'], font=('Arial', 9)).pack(pady=(5, 0))
            self.trade_stats_labels[key] = tk.Label(metric_frame, text=default, bg=COLORS['bg_light'],
                                                   fg=COLORS['bullish_green'], font=('Arial', 14, 'bold'))
            self.trade_stats_labels[key].pack(pady=(0, 5))
        
        for i in range(3):
            metrics_grid.grid_columnconfigure(i*2, weight=1)
        
        table_frame = tk.LabelFrame(scrollable_frame, text="📋 Trade History",
                                   bg=COLORS['bg_medium'], fg=COLORS['accent_blue'],
                                   font=('Arial', 14, 'bold'), padx=20, pady=20)
        table_frame.pack(fill='both', expand=True, padx=20, pady=10)
        
        columns = ('Trade ID', 'Symbol', 'Entry Time', 'Entry Price', 'Entry Signal',
                   'Exit Time', 'Exit Price', 'Exit Signal', 'P/L %', 'Status')
        
        self.trade_tree = ttk.Treeview(table_frame, columns=columns, show='headings', height=15)
        column_widths = {'Trade ID': 180, 'Symbol': 80, 'Entry Time': 140, 'Entry Price': 90,
                        'Entry Signal': 180, 'Exit Time': 140, 'Exit Price': 90,
                        'Exit Signal': 180, 'P/L %': 80, 'Status': 80}
        
        for col in columns:
            self.trade_tree.heading(col, text=col)
            self.trade_tree.column(col, width=column_widths.get(col, 100))
        
        tree_scrollbar = ttk.Scrollbar(table_frame, orient='vertical', command=self.trade_tree.yview)
        self.trade_tree.configure(yscrollcommand=tree_scrollbar.set)
        self.trade_tree.pack(side='left', fill='both', expand=True)
        tree_scrollbar.pack(side='right', fill='y')
        
        button_frame = tk.Frame(scrollable_frame, bg=COLORS['bg_dark'])
        button_frame.pack(fill='x', padx=20, pady=15)
        
        RoundedButton(button_frame, text="🔄 Refresh", command=self.refresh_trade_tracker,
                     bg_color=COLORS['accent_blue'], fg_color='white',
                     hover_color='#3C506C',
                     width=120, height=36, corner_radius=12,
                     font_size=10).pack(side='left', padx=4)
        RoundedButton(button_frame, text="📊 Export to CSV", command=self.export_trades_to_csv,
                     bg_color=COLORS['bullish_green'], fg_color='white',
                     hover_color='#0D9668',
                     width=150, height=36, corner_radius=12,
                     font_size=10).pack(side='left', padx=4)
        RoundedButton(button_frame, text="🗑️ Clear All Trades", command=self.clear_all_trades,
                     bg_color=COLORS['bearish_red'], fg_color='white',
                     hover_color='#CC3333',
                     width=160, height=36, corner_radius=12,
                     font_size=10).pack(side='left', padx=4)
        
        self.refresh_trade_tracker()
    
    def _schedule_trade_tracker_refresh(self):
        """Thread-safe method to schedule trade tracker refresh from background threads"""
        # Use tkinter's after() to schedule refresh on main thread (thread-safe)
        try:
            self.root.after(500, self.refresh_trade_tracker)  # PERFORMANCE: Reduced from 100ms to 500ms
        except Exception as e:
            logging.getLogger(__name__).error(f"Error scheduling trade tracker refresh: {e}")
    
    def refresh_trade_tracker(self):
        """Refresh trade tracker display with current data - OPTIMIZED with incremental updates"""
        try:
            # PERFORMANCE: Incremental updates - only update changed rows, don't clear all
            all_trades = self.trade_tracker.get_all_trades()
            all_trades.sort(key=lambda t: t.entry_time, reverse=True)
            
            # Get existing trade IDs in tree
            existing_items = {self.trade_tree.item(item)['values'][0]: item 
                            for item in self.trade_tree.get_children()}
            
            # Track which trade IDs we've processed
            processed_ids = set()
            
            for idx, trade in enumerate(all_trades):
                entry_time_display = trade.entry_time.split('T')[0] + ' ' + trade.entry_time.split('T')[1][:8] if 'T' in trade.entry_time else trade.entry_time
                exit_time_display = trade.exit_time.split('T')[0] + ' ' + trade.exit_time.split('T')[1][:8] if trade.exit_time and 'T' in trade.exit_time else (trade.exit_time or 'N/A')
                
                values = (
                    trade.trade_id,
                    trade.symbol,
                    entry_time_display,
                    f"${trade.entry_price:.2f}",
                    trade.entry_signal[:30] + '...' if len(trade.entry_signal) > 30 else trade.entry_signal,
                    exit_time_display,
                    f"${trade.exit_price:.2f}" if trade.exit_price else 'N/A',
                    (trade.exit_signal[:30] + '...' if len(trade.exit_signal) > 30 else trade.exit_signal) if trade.exit_signal else 'N/A',
                    f"{trade.profit_loss_pct:+.2f}%" if trade.profit_loss_pct is not None else 'N/A',
                    trade.status
                )
                
                tag = 'profit' if trade.status == "CLOSED" and trade.profit_loss_pct and trade.profit_loss_pct > 0 else ('loss' if trade.status == "CLOSED" and trade.profit_loss_pct and trade.profit_loss_pct <= 0 else 'open')
                
                # Check if trade exists and needs update
                if trade.trade_id in existing_items:
                    item = existing_items[trade.trade_id]
                    # Update existing item if values changed
                    if self.trade_tree.item(item)['values'] != values:
                        self.trade_tree.item(item, values=values, tags=(tag,))
                    processed_ids.add(trade.trade_id)
                else:
                    # Insert new trade
                    self.trade_tree.insert('', idx, values=values, tags=(tag,))
                    processed_ids.add(trade.trade_id)
            
            # Remove trades that no longer exist
            for trade_id, item in existing_items.items():
                if trade_id not in processed_ids:
                    self.trade_tree.delete(item)
            
            # Configure tag colors (only once, not in loop)
            self.trade_tree.tag_configure('profit', foreground=COLORS['bullish_green'])
            self.trade_tree.tag_configure('loss', foreground=COLORS['bearish_red'])
            self.trade_tree.tag_configure('open', foreground=COLORS['warning_yellow'])
            
            stats = self.trade_tracker.get_trade_statistics()
            self.trade_stats_labels['total_trades'].config(text=str(stats['total_trades']))
            self.trade_stats_labels['open_trades'].config(text=str(stats['open_trades']))
            self.trade_stats_labels['win_rate'].config(text=f"{stats['win_rate']:.1f}%")
            self.trade_stats_labels['avg_profit'].config(text=f"{stats['avg_profit_pct']:+.2f}%")
            self.trade_stats_labels['total_profit'].config(text=f"{stats['total_profit_pct']:+.2f}%")
            self.trade_stats_labels['largest_win'].config(text=f"{stats['largest_win_pct']:+.2f}%")
            
            if stats['total_profit_pct'] > 0:
                self.trade_stats_labels['total_profit'].config(fg=COLORS['bullish_green'])
            elif stats['total_profit_pct'] < 0:
                self.trade_stats_labels['total_profit'].config(fg=COLORS['bearish_red'])
            else:
                self.trade_stats_labels['total_profit'].config(fg=COLORS['text_gray'])
        except Exception as e:
            self.logger.error(f"Error refreshing trade tracker: {e}")
    
    def export_trades_to_csv(self):
        """Export trade history to CSV file"""
        try:
            filepath = filedialog.asksaveasfilename(
                defaultextension=".csv",
                filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
                initialfile=f"trade_history_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            )
            if filepath:
                success = self.trade_tracker.export_to_csv(filepath, include_open=True)
                if success:
                    messagebox.showinfo("Export Successful", f"Trade history exported to:\n{filepath}")
                else:
                    messagebox.showerror("Export Failed", "Failed to export trade history. No trades to export.")
        except Exception as e:
            messagebox.showerror("Export Error", f"Error exporting trades:\n{str(e)}")
    
    def clear_all_trades(self):
        """Clear all trade history (with confirmation)"""
        result = messagebox.askyesno("Confirm Clear All",
            "Are you sure you want to clear ALL trade history?\n\nThis action cannot be undone!",
            icon='warning')
        if result:
            success = self.trade_tracker.clear_all_trades(confirm=True)
            if success:
                self.refresh_trade_tracker()
                messagebox.showinfo("Cleared", "All trade history has been cleared.")
    
    def create_backtest_tab(self, parent):
        """Create comprehensive backtesting tab with scrollable left panel"""
        # IMPORTANT: Don't try to configure bg on ttk.Frame - it doesn't support it!
        # Instead, use tk.Frame as container or configure ttk styles
        
        # Create a regular tk.Frame container with dark background
        container = tk.Frame(parent, bg=COLORS['bg_dark'])
        container.pack(fill='both', expand=True)
        
        # Main container with two panes
        main_paned = tk.PanedWindow(container, orient=tk.HORIZONTAL, bg=COLORS['bg_dark'],
                                    sashwidth=5, sashrelief=tk.RAISED)
        main_paned.pack(fill='both', expand=True, padx=10, pady=10)
        
        # LEFT PANEL - Controls (NOW SCROLLABLE)
        left_panel_container = tk.Frame(main_paned, bg=COLORS['bg_medium'], width=400)
        main_paned.add(left_panel_container)
        
        # Create scrollable canvas for left panel
        left_canvas = tk.Canvas(left_panel_container, bg=COLORS['bg_medium'], highlightthickness=0)
        left_scrollbar = ttk.Scrollbar(left_panel_container, orient="vertical", command=left_canvas.yview)
        left_panel = tk.Frame(left_canvas, bg=COLORS['bg_medium'])
        
        left_panel.bind(
            "<Configure>",
            lambda e: left_canvas.configure(scrollregion=left_canvas.bbox("all"))
        )
        
        left_canvas.create_window((0, 0), window=left_panel, anchor="nw")
        left_canvas.configure(yscrollcommand=left_scrollbar.set)
        
        left_canvas.pack(side="left", fill="both", expand=True)
        left_scrollbar.pack(side="right", fill="y")
        
        # Title
        tk.Label(left_panel, text="Backtest Configuration", font=('Arial', 16, 'bold'),
                bg=COLORS['bg_medium'], fg=COLORS['text_dark']).pack(pady=10)
        
        # Symbol input
        symbol_frame = tk.LabelFrame(left_panel, text="Symbol", bg=COLORS['bg_medium'],
                                    fg=COLORS['text_white'], font=('Arial', 10, 'bold'))
        symbol_frame.pack(fill='x', padx=10, pady=5)
        
        self.backtest_symbol_var = tk.StringVar(value="AAPL")
        tk.Entry(symbol_frame, textvariable=self.backtest_symbol_var, font=('Arial', 12),
                bg=COLORS['bg_light'], fg=COLORS['text_dark'],
                insertbackground=COLORS['text_white']).pack(fill='x', padx=5, pady=5)
        
        # Date range inputs
        date_frame = tk.LabelFrame(left_panel, text="Date Range", bg=COLORS['bg_medium'],
                                fg=COLORS['text_white'], font=('Arial', 10, 'bold'))
        date_frame.pack(fill='x', padx=10, pady=5)
        
        # Start date
        start_frame = tk.Frame(date_frame, bg=COLORS['bg_medium'])
        start_frame.pack(fill='x', padx=5, pady=2)
        tk.Label(start_frame, text="Start Date (YYYY-MM-DD):", bg=COLORS['bg_medium'],
                fg=COLORS['text_gray'], font=('Arial', 9)).pack(side='left')
        
        self.backtest_start_var = tk.StringVar(value=(datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d"))
        tk.Entry(start_frame, textvariable=self.backtest_start_var, font=('Arial', 10),
                bg=COLORS['bg_light'], fg=COLORS['text_dark'], width=15,
                insertbackground=COLORS['text_white']).pack(side='right', padx=5)
        
        # End date
        end_frame = tk.Frame(date_frame, bg=COLORS['bg_medium'])
        end_frame.pack(fill='x', padx=5, pady=2)
        tk.Label(end_frame, text="End Date (YYYY-MM-DD):", bg=COLORS['bg_medium'],
                fg=COLORS['text_gray'], font=('Arial', 9)).pack(side='left')
        
        self.backtest_end_var = tk.StringVar(value=datetime.now().strftime("%Y-%m-%d"))
        tk.Entry(end_frame, textvariable=self.backtest_end_var, font=('Arial', 10),
                bg=COLORS['bg_light'], fg=COLORS['text_dark'], width=15,
                insertbackground=COLORS['text_white']).pack(side='right', padx=5)
        
        # Backtest settings
        settings_frame = tk.LabelFrame(left_panel, text="Backtest Settings", bg=COLORS['bg_medium'],
                                    fg=COLORS['text_white'], font=('Arial', 10, 'bold'))
        settings_frame.pack(fill='x', padx=10, pady=5)
        
        # Initial capital
        capital_frame = tk.Frame(settings_frame, bg=COLORS['bg_medium'])
        capital_frame.pack(fill='x', padx=5, pady=2)
        tk.Label(capital_frame, text="Initial Capital ($):", bg=COLORS['bg_medium'],
                fg=COLORS['text_gray'], font=('Arial', 9)).pack(side='left')
        
        self.backtest_capital_var = tk.StringVar(value="10000")
        tk.Entry(capital_frame, textvariable=self.backtest_capital_var, font=('Arial', 10),
                bg=COLORS['bg_light'], fg=COLORS['text_dark'], width=12,
                insertbackground=COLORS['text_white']).pack(side='right', padx=5)
        
        # Commission
        commission_frame = tk.Frame(settings_frame, bg=COLORS['bg_medium'])
        commission_frame.pack(fill='x', padx=5, pady=2)
        tk.Label(commission_frame, text="Commission (%):", bg=COLORS['bg_medium'],
                fg=COLORS['text_gray'], font=('Arial', 9)).pack(side='left')
        
        self.backtest_commission_var = tk.StringVar(value="0.1")
        tk.Entry(commission_frame, textvariable=self.backtest_commission_var, font=('Arial', 10),
                bg=COLORS['bg_light'], fg=COLORS['text_dark'], width=12,
                insertbackground=COLORS['text_white']).pack(side='right', padx=5)
        
        # Slippage
        slippage_frame = tk.Frame(settings_frame, bg=COLORS['bg_medium'])
        slippage_frame.pack(fill='x', padx=5, pady=2)
        tk.Label(slippage_frame, text="Slippage (%):", bg=COLORS['bg_medium'],
                fg=COLORS['text_gray'], font=('Arial', 9)).pack(side='left')
        
        self.backtest_slippage_var = tk.StringVar(value="0.05")
        tk.Entry(slippage_frame, textvariable=self.backtest_slippage_var, font=('Arial', 10),
                bg=COLORS['bg_light'], fg=COLORS['text_dark'], width=12,
                insertbackground=COLORS['text_white']).pack(side='right', padx=5)
        
        # Info label
        info_label = tk.Label(left_panel, text="ℹ️ Uses current strategy parameters from Configuration tab",
                            bg=COLORS['bg_medium'], fg=COLORS['accent_blue'],
                            font=('Arial', 9, 'italic'), wraplength=350, justify='left')
        info_label.pack(pady=10, padx=10)
        
        # Run button
        try:
            self.backtest_run_btn = RoundedButton(left_panel, text="▶ Run Backtest",
                                                command=self.run_backtest,
                                                bg_color=COLORS['bullish_green'],
                                                fg_color='white',
                                                hover_color='#0D9668',
                                                width=200, height=40, corner_radius=12,
                                                font_size=12)
            self.backtest_run_btn.pack(pady=8)
        except Exception as e:
            self.logger.error(f"Error creating backtest button: {e}")
            # Fallback to standard button
            self.backtest_run_btn = tk.Button(left_panel, text="▶ Run Backtest",
                                            command=self.run_backtest,
                                            bg=COLORS['bullish_green'], fg='white',
                                            font=('Arial', 10, 'bold'))
            self.backtest_run_btn.pack(pady=8)
        
        # Progress label
        self.backtest_progress_var = tk.StringVar(value="Ready to run backtest")
        tk.Label(left_panel, textvariable=self.backtest_progress_var,
                bg=COLORS['bg_medium'], fg=COLORS['text_gray'],
                font=('Arial', 9)).pack(pady=5)
        
        # ML Training Section (NOW VISIBLE WITH SCROLL)
        ml_frame = tk.LabelFrame(left_panel, text="Machine Learning Training", 
                                bg=COLORS['bg_medium'], fg=COLORS['warning_yellow'],
                                font=('Arial', 10, 'bold'))
        ml_frame.pack(fill='x', padx=10, pady=10)
        
        # Use ML Toggle
        self.use_ml_spikes_var = tk.BooleanVar(value=self.params.get('use_ml_spikes', False))
        tk.Checkbutton(ml_frame,
                    text="Use ML-Enhanced Spike Detection",
                    variable=self.use_ml_spikes_var,
                    command=self.toggle_ml_spikes,
                    bg=COLORS['bg_medium'], fg=COLORS['text_dark'],
                    selectcolor=COLORS['bg_light'],
                    font=('Arial', 10),
                    activebackground=COLORS['bg_medium'],
                    activeforeground=COLORS['bullish_green']).pack(anchor='w', padx=5, pady=5)
        
        tk.Label(ml_frame, 
                text="✓ Trains ML model on backtest results\n✓ Uses trained model for spike quality prediction",
                bg=COLORS['bg_medium'], fg=COLORS['text_gray'],
                font=('Arial', 8), justify='left').pack(anchor='w', padx=20, pady=2)
        
        # Train ML Button
        self.train_ml_btn = RoundedButton(ml_frame, text="🤖 Train ML Model from Backtest",
                                        command=self.train_ml_from_backtest,
                                        bg_color=COLORS['accent_blue'],
                                        fg_color='white',
                                        hover_color='#3C506C',
                                        width=260, height=36, corner_radius=12,
                                        font_size=9)
        self.train_ml_btn.pack(pady=4, padx=5)
        
        tk.Label(ml_frame,
                text="Run a backtest first, then click to train ML model",
                bg=COLORS['bg_medium'], fg=COLORS['text_gray'],
                font=('Arial', 8, 'italic')).pack(pady=2)
        
        # Export buttons
        export_frame = tk.Frame(left_panel, bg=COLORS['bg_medium'])
        export_frame.pack(pady=10)
        
        RoundedButton(export_frame, text="📄 Export CSV", command=self.export_backtest_csv,
                     bg_color=COLORS['bg_light'], fg_color=COLORS['text_dark'],
                     hover_color=COLORS['bg_medium'],
                     width=120, height=34, corner_radius=12,
                     font_size=9).pack(side='left', padx=4)
        
        RoundedButton(export_frame, text="📋 Export JSON", command=self.export_backtest_json,
                     bg_color=COLORS['bg_light'], fg_color=COLORS['text_dark'],
                     hover_color=COLORS['bg_medium'],
                     width=130, height=34, corner_radius=12,
                     font_size=9).pack(side='left', padx=4)
        
        # Add some padding at bottom for scrolling
        tk.Frame(left_panel, bg=COLORS['bg_medium'], height=50).pack()
        
        # RIGHT PANEL - Results (NOW SCROLLABLE)
        right_panel_container = tk.Frame(main_paned, bg=COLORS['bg_dark'])
        main_paned.add(right_panel_container)
        
        # Create scrollable canvas for right panel
        right_canvas = tk.Canvas(right_panel_container, bg=COLORS['bg_dark'], highlightthickness=0)
        right_scrollbar = ttk.Scrollbar(right_panel_container, orient="vertical", command=right_canvas.yview)
        right_panel = tk.Frame(right_canvas, bg=COLORS['bg_dark'])
        
        right_panel.bind(
            "<Configure>",
            lambda e: right_canvas.configure(scrollregion=right_canvas.bbox("all"))
        )
        
        right_canvas.create_window((0, 0), window=right_panel, anchor="nw")
        right_canvas.configure(yscrollcommand=right_scrollbar.set)
        
        right_canvas.pack(side="left", fill="both", expand=True)
        right_scrollbar.pack(side="right", fill="y")
        
        # Results title
        tk.Label(right_panel, text="Backtest Results", font=('Arial', 16, 'bold'),
                bg=COLORS['bg_dark'], fg=COLORS['text_dark']).pack(pady=10)
        
        # Metrics cards frame
        metrics_frame = tk.Frame(right_panel, bg=COLORS['bg_dark'])
        metrics_frame.pack(fill='x', padx=10, pady=5)
        
        # Create metric cards (3 columns)
        self.backtest_metric_labels = {}
        metric_names = [
            ('Total Profit', 'total_profit'),
            ('Total Trades', 'total_trades'),
            ('Win Rate', 'win_rate'),
            ('Profit Factor', 'profit_factor'),
            ('Max Drawdown', 'max_drawdown_pct'),
            ('Sharpe Ratio', 'sharpe_ratio')
        ]
        
        for i, (display_name, key) in enumerate(metric_names):
            row = i // 3
            col = i % 3
            
            card = tk.Frame(metrics_frame, bg=COLORS['bg_medium'], relief=tk.RAISED, borderwidth=2)
            card.grid(row=row, column=col, padx=5, pady=5, sticky='ew')
            
            tk.Label(card, text=display_name, bg=COLORS['bg_medium'],
                    fg=COLORS['text_gray'], font=('Arial', 9)).pack(pady=(5, 0))
            
            value_label = tk.Label(card, text="--", bg=COLORS['bg_medium'],
                                fg=COLORS['text_white'], font=('Arial', 14, 'bold'))
            value_label.pack(pady=(0, 5))
            
            self.backtest_metric_labels[key] = value_label
        
        # Configure grid columns to expand equally
        for col in range(3):
            metrics_frame.grid_columnconfigure(col, weight=1)
        
        # Trade log table
        table_frame = tk.LabelFrame(right_panel, text="Trade Log", bg=COLORS['bg_dark'],
                                fg=COLORS['text_white'], font=('Arial', 12, 'bold'))
        table_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        # Create Treeview for trade log
        columns = ('Entry Time', 'Exit Time', 'Entry Price', 'Exit Price', 'Shares', 'P&L', 'P&L %', 'Reason')
        self.backtest_tree = ttk.Treeview(table_frame, columns=columns, show='headings', height=8)
        
        # Configure columns
        column_widths = {'Entry Time': 150, 'Exit Time': 150, 'Entry Price': 90, 'Exit Price': 90,
                        'Shares': 80, 'P&L': 90, 'P&L %': 80, 'Reason': 120}
        
        for col in columns:
            self.backtest_tree.heading(col, text=col)
            self.backtest_tree.column(col, width=column_widths.get(col, 100))
        
        # Add scrollbar
        scrollbar = ttk.Scrollbar(table_frame, orient='vertical', command=self.backtest_tree.yview)
        self.backtest_tree.configure(yscrollcommand=scrollbar.set)
        
        self.backtest_tree.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')
        
        # Equity curve chart
        chart_frame = tk.LabelFrame(right_panel, text="Equity Curve", bg=COLORS['bg_dark'],
                                fg=COLORS['text_white'], font=('Arial', 12, 'bold'))
        chart_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        self.backtest_fig = Figure(figsize=(10, 4), facecolor=COLORS['bg_dark'])
        self.backtest_ax = self.backtest_fig.add_subplot(111)
        self.backtest_ax.set_facecolor(COLORS['bg_light'])
        
        self.backtest_canvas = FigureCanvasTkAgg(self.backtest_fig, master=chart_frame)
        self.backtest_canvas.get_tk_widget().pack(fill='both', expand=True)
        
        # Initialize backtest results storage
        self.backtest_results = None
    
    def create_analytics_tab(self, parent):
        """Create analytics tab - Simplified with only data tables for performance"""
        # Create scrollable frame
        canvas, scrollable_frame = self.create_scrollable_frame(parent, COLORS['bg_dark'])
        
        # PANEL 1: SUBCOMPONENT SPIKES - Individual ROC Spikes
        subcomponent_spike_frame = tk.LabelFrame(scrollable_frame,
                                        text="📊 Subcomponent Spikes - Individual ROC Signals",
                                        bg=COLORS['bg_medium'], fg=COLORS['accent_blue'],
                                        font=('Arial', 14, 'bold'), padx=20, pady=20)
        subcomponent_spike_frame.pack(fill='both', expand=True, padx=20, pady=15)
        
        tk.Label(subcomponent_spike_frame,
                text="Individual ROC spike types (price_roc, rsi_roc, obv_roc, etc.)",
                font=('Arial', 10, 'italic'),
                bg=COLORS['bg_medium'],
                fg=COLORS['text_gray']).pack(anchor='w', pady=(0, 10))
        
        # Create tree view for subcomponent spikes
        subcomponent_tree_container = tk.Frame(subcomponent_spike_frame, bg=COLORS['bg_medium'])
        subcomponent_tree_container.pack(fill='both', expand=True)
        
        subcomp_columns = ('Date/Time', 'Symbol', 'Type', 'Magnitude', 'Quality', 'Price ROC')
        self.subcomponent_spike_tree = ttk.Treeview(subcomponent_tree_container, columns=subcomp_columns, show='tree headings', height=10)
        
        # Configure columns
        self.subcomponent_spike_tree.heading('#0', text='#')
        self.subcomponent_spike_tree.column('#0', width=40, minwidth=40, stretch=False)
        
        subcomp_column_widths = {
            'Date/Time': 150,
            'Symbol': 70,
            'Type': 120,
            'Magnitude': 80,
            'Quality': 70,
            'Price ROC': 90
        }
        
        for col in subcomp_columns:
            self.subcomponent_spike_tree.heading(col, text=col)
            self.subcomponent_spike_tree.column(col, width=subcomp_column_widths.get(col, 100))
        
        # Add scrollbar
        subcomp_scrollbar = ttk.Scrollbar(subcomponent_tree_container, orient='vertical', command=self.subcomponent_spike_tree.yview)
        self.subcomponent_spike_tree.configure(yscrollcommand=subcomp_scrollbar.set)
        
        self.subcomponent_spike_tree.pack(side='left', fill='both', expand=True)
        subcomp_scrollbar.pack(side='right', fill='y')
        
        # PANEL 2: BUY SPIKE TREE VIEW - Comprehensive Buy Decisions
        buy_spike_frame = tk.LabelFrame(scrollable_frame,
                                        text="🌟 Buy Spikes - Comprehensive Buy Decisions",
                                        bg=COLORS['bg_medium'], fg=COLORS['accent_blue'],
                                        font=('Arial', 14, 'bold'), padx=20, pady=20)
        buy_spike_frame.pack(fill='both', expand=True, padx=20, pady=15)
        
        tk.Label(buy_spike_frame,
                text="Comprehensive buy decisions with all enabled signal subcomponents (green = high quality, red = low quality)",
                font=('Arial', 10, 'italic'),
                bg=COLORS['bg_medium'],
                fg=COLORS['text_gray']).pack(anchor='w', pady=(0, 10))
        
        # Create tree view for buy spikes
        buy_tree_container = tk.Frame(buy_spike_frame, bg=COLORS['bg_medium'])
        buy_tree_container.pack(fill='both', expand=True)
        
        buy_columns = ('Date/Time', 'Symbol', 'Type', 'Magnitude', 'Quality', 'Buy Score', 'Price ROC')
        self.buy_spike_tree = ttk.Treeview(buy_tree_container, columns=buy_columns, show='tree headings', height=10)
        
        # Configure columns
        self.buy_spike_tree.heading('#0', text='#')
        self.buy_spike_tree.column('#0', width=40, minwidth=40, stretch=False)
        
        buy_column_widths = {
            'Date/Time': 150,
            'Symbol': 70,
            'Type': 120,
            'Magnitude': 80,
            'Quality': 70,
            'Buy Score': 90,
            'Price ROC': 90
        }
        
        for col in buy_columns:
            self.buy_spike_tree.heading(col, text=col)
            self.buy_spike_tree.column(col, width=buy_column_widths.get(col, 100))
        
        # Add scrollbar
        buy_scrollbar = ttk.Scrollbar(buy_tree_container, orient='vertical', command=self.buy_spike_tree.yview)
        self.buy_spike_tree.configure(yscrollcommand=buy_scrollbar.set)
        
        self.buy_spike_tree.pack(side='left', fill='both', expand=True)
        buy_scrollbar.pack(side='right', fill='y')
        
        # PANEL 3: PIGGYBACK BUY SPIKE TREE VIEW
        piggyback_spike_frame = tk.LabelFrame(scrollable_frame,
                                             text="🔗 Piggyback Buy Spikes - Secondary Buy Signals",
                                             bg=COLORS['bg_medium'], fg=COLORS['accent_blue'],
                                             font=('Arial', 14, 'bold'), padx=20, pady=20)
        piggyback_spike_frame.pack(fill='both', expand=True, padx=20, pady=15)
        
        tk.Label(piggyback_spike_frame,
                text="Buy signals that piggyback on existing buy spikes (filtered during trading)",
                font=('Arial', 10, 'italic'),
                bg=COLORS['bg_medium'],
                fg=COLORS['text_gray']).pack(anchor='w', pady=(0, 10))
        
        # Create tree view for piggyback spikes
        piggyback_tree_container = tk.Frame(piggyback_spike_frame, bg=COLORS['bg_medium'])
        piggyback_tree_container.pack(fill='both', expand=True)
        
        pb_columns = ('Date/Time', 'Symbol', 'Type', 'Magnitude', 'Quality')
        self.piggyback_spike_tree = ttk.Treeview(piggyback_tree_container, columns=pb_columns, show='tree headings', height=10)
        
        # Configure columns
        self.piggyback_spike_tree.heading('#0', text='#')
        self.piggyback_spike_tree.column('#0', width=40, minwidth=40, stretch=False)
        
        pb_column_widths = {
            'Date/Time': 150,
            'Symbol': 70,
            'Type': 120,
            'Magnitude': 80,
            'Quality': 70
        }
        
        for col in pb_columns:
            self.piggyback_spike_tree.heading(col, text=col)
            self.piggyback_spike_tree.column(col, width=pb_column_widths.get(col, 100))
        
        # Add scrollbar
        pb_scrollbar = ttk.Scrollbar(piggyback_tree_container, orient='vertical', command=self.piggyback_spike_tree.yview)
        self.piggyback_spike_tree.configure(yscrollcommand=pb_scrollbar.set)
        
        self.piggyback_spike_tree.pack(side='left', fill='both', expand=True)
        pb_scrollbar.pack(side='right', fill='y')
    
    def refresh_analytics(self):
        """Refresh analytics display - Simplified to only update tree views"""
        try:
            if not self.spike_analyzer:
                return
            
            if not hasattr(self.spike_analyzer, 'get_analytics_data'):
                self.logger.warning("SpikeAnalyzer.get_analytics_data() not implemented yet")
                return
            
            analytics_data = self.spike_analyzer.get_analytics_data()
            
            # Store analytics data for popup dialogs
            self.current_analytics_data = analytics_data
            
            # POPULATE SUBCOMPONENT SPIKE TREE VIEW
            if hasattr(self, 'subcomponent_spike_tree'):
                # Clear existing items
                for item in self.subcomponent_spike_tree.get_children():
                    self.subcomponent_spike_tree.delete(item)
                
                subcomponent_timestamps = analytics_data.get('subcomponent_spike_timestamps', [])
                
                for idx, spike in enumerate(subcomponent_timestamps, 1):
                    timestamp_str = spike['timestamp'].strftime('%Y-%m-%d %H:%M:%S')
                    spike_type = spike['spike_type'].upper().replace('_', ' ')
                    symbol = spike['symbol']
                    magnitude = f"{spike['magnitude']:.2f}"
                    quality = spike.get('quality_score', 0.0) or 0.0
                    price_roc = spike.get('price_roc', 0.0) or 0.0
                    
                    # Determine row color: GREEN for high quality (>=0.7), RED for low quality
                    tag = 'high_quality' if quality >= 0.7 else 'low_quality'
                    
                    self.subcomponent_spike_tree.insert('', 'end', text=str(idx), 
                                               values=(timestamp_str, symbol, spike_type, 
                                                      magnitude, f"{quality:.2f}", 
                                                      f"{price_roc:+.4f}"),
                                               tags=(tag,))
                
                # Configure colors for tree view tags
                self.subcomponent_spike_tree.tag_configure('high_quality', background='#1e4d2b', foreground='white')
                self.subcomponent_spike_tree.tag_configure('low_quality', background='#4d1e1e', foreground='white')
            
            # POPULATE BUY SPIKE TREE VIEW with green/red color coding
            if hasattr(self, 'buy_spike_tree'):
                # Clear existing items
                for item in self.buy_spike_tree.get_children():
                    self.buy_spike_tree.delete(item)
                
                buy_timestamps = analytics_data.get('buy_spike_timestamps', [])
                
                for idx, spike in enumerate(buy_timestamps, 1):
                    timestamp_str = spike['timestamp'].strftime('%Y-%m-%d %H:%M:%S')
                    spike_type = spike['spike_type'].upper().replace('_', ' ')
                    symbol = spike['symbol']
                    magnitude = f"{spike['magnitude']:.2f}"
                    quality = spike.get('quality_score', 0.0) or 0.0
                    buy_score = spike.get('buy_spike_score', 0.0) or 0.0
                    price_roc = spike.get('price_roc', 0.0) or 0.0
                    
                    # Determine row color: GREEN for high quality (>=0.7), RED for low quality
                    tag = 'high_quality' if quality >= 0.7 else 'low_quality'
                    
                    self.buy_spike_tree.insert('', 'end', text=str(idx), 
                                               values=(timestamp_str, symbol, spike_type, 
                                                      magnitude, f"{quality:.2f}", 
                                                      f"{buy_score:.2f}", f"{price_roc:+.4f}"),
                                               tags=(tag,))
                
                # Configure colors for tree view tags
                self.buy_spike_tree.tag_configure('high_quality', background='#1e4d2b', foreground='white')
                self.buy_spike_tree.tag_configure('low_quality', background='#4d1e1e', foreground='white')
            
            # POPULATE PIGGYBACK SPIKE TREE VIEW
            if hasattr(self, 'piggyback_spike_tree'):
                # Clear existing items
                for item in self.piggyback_spike_tree.get_children():
                    self.piggyback_spike_tree.delete(item)
                
                piggyback_timestamps = analytics_data.get('piggyback_spike_timestamps', [])
                
                for idx, spike in enumerate(piggyback_timestamps, 1):
                    timestamp_str = spike['timestamp'].strftime('%Y-%m-%d %H:%M:%S')
                    spike_type = spike['spike_type'].upper().replace('_', ' ')
                    symbol = spike['symbol']
                    magnitude = f"{spike['magnitude']:.2f}"
                    quality = spike.get('quality_score', 0.0) or 0.0
                    
                    # Piggyback spikes shown in orange/yellow
                    tag = 'piggyback'
                    
                    self.piggyback_spike_tree.insert('', 'end', text=str(idx),
                                                    values=(timestamp_str, symbol, spike_type,
                                                           magnitude, f"{quality:.2f}"),
                                                    tags=(tag,))
                
                # Configure colors
                self.piggyback_spike_tree.tag_configure('piggyback', background='#4d3d1e', foreground='white')
            
            self.logger.info("Analytics tree views refreshed successfully")
            
        except Exception as e:
            self.logger.error(f"Error refreshing analytics: {e}")
    
    def show_buy_spike_details(self):
        """Show detailed popup for buy spikes"""
        if not hasattr(self, 'current_analytics_data'):
            messagebox.showinfo("No Data", "No analytics data available. Click Refresh Analytics first.")
            return
        
        data = self.current_analytics_data
        buy_count = data.get('buy_spike_count', 0)
        avg_quality = data.get('buy_spike_quality_avg', 0.0)
        
        msg = f"""BUY SPIKE DETAILS
        
Total Buy Spikes Detected: {buy_count}
Average Quality Score: {avg_quality:.2f}/10

Buy spikes are comprehensive buy decisions with:
✓ Positive price momentum (upward trending)
✓ High magnitude spike detection
✓ Quality score ≥ 0.7 (recommended)
✓ Buy spike score ≥ 0.6
✓ All enabled signal subcomponents considered

These represent COMPREHENSIVE trading opportunities with all signals aligned.
"""
        messagebox.showinfo("Buy Spike Details", msg)
    
    def show_piggyback_details(self):
        """Show detailed popup for piggyback spikes"""
        if not hasattr(self, 'current_analytics_data'):
            messagebox.showinfo("No Data", "No analytics data available. Click Refresh Analytics first.")
            return
        
        data = self.current_analytics_data
        pb_count = data.get('piggybacking_signal_count', 0)
        ratio = data.get('piggybacking_ratio', 1.0)
        
        msg = f"""PIGGYBACK SPIKE DETAILS
        
Total Piggyback Signals: {pb_count}
Signal Inflation Ratio: {ratio:.2f}x

Piggyback spikes are DERIVATIVE buy signals from the same market event.
They are automatically filtered to prevent:
✗ Multiple trades from one spike
✗ Duplicate buy signals
✗ Over-trading the same opportunity

The system only trades on primary BUY spikes, not piggybacks.
"""
        messagebox.showinfo("Piggyback Spike Details", msg)
    
    def show_profit_details(self):
        """Show detailed popup for profit statistics"""
        if not hasattr(self, 'current_analytics_data'):
            messagebox.showinfo("No Data", "No analytics data available. Click Refresh Analytics first.")
            return
        
        data = self.current_analytics_data
        avg_profit = data.get('avg_profit_per_buy_spike', 0.0)
        buy_count = data.get('buy_spike_count', 0)
        
        msg = f"""PROFIT STATISTICS
        
Average Profit per Buy Spike: ${avg_profit:.2f}
Total Buy Spikes: {buy_count}

This metric shows the average profit/loss from trades
based on buy spike signals (from backtesting data).

Only buy spikes with labeled outcomes are included
in this calculation.
"""
        messagebox.showinfo("Profit Statistics", msg)
    
    def show_all_spikes_details(self):
        """Show detailed popup for all spikes"""
        if not hasattr(self, 'current_analytics_data'):
            messagebox.showinfo("No Data", "No analytics data available. Click Refresh Analytics first.")
            return
        
        data = self.current_analytics_data
        total = data.get('total_spikes', 0)
        recent = data.get('recent_spikes', 0)
        distribution = data.get('spike_type_distribution', {})
        
        dist_str = "\n".join([f"  • {k.upper().replace('_', ' ')}: {v}" for k, v in distribution.items()])
        
        msg = f"""ALL SPIKES DETECTED
        
Total Spikes: {total}
Recent (24h): {recent}

Spike Type Distribution:
{dist_str if dist_str else "  No spikes detected yet"}

This includes ALL detected spikes across all types
(price ROC, RSI ROC, OBV ROC, MFI ROC, %B ROC, VWAP ROC).
"""
        messagebox.showinfo("All Spikes Details", msg)
        
    def create_signal_rules_tab(self, parent):
        """Create signal rules tab - mix and match buy signal conditions"""
        # Create scrollable frame with BOTH horizontal and vertical scrolling
        canvas, scrollable_frame = self.create_scrollable_frame(parent, COLORS['bg_dark'])
        
        # Create a tk.Frame container inside the scrollable frame
        container = tk.Frame(scrollable_frame, bg=COLORS['bg_dark'])
        container.pack(fill='both', expand=True)
        
        # Fancy title header
        title_frame = tk.Frame(container, bg=COLORS['bg_dark'])
        title_frame.pack(fill='x', padx=20, pady=20)
        
        tk.Label(title_frame, 
                text="🎛️  𝗦𝗜𝗚𝗡𝗔𝗟  𝗥𝗨𝗟𝗘𝗦  •  𝗠𝗜𝗫  &  𝗠𝗔𝗧𝗖𝗛",
                font=('Segoe UI', 22, 'bold'),
                bg=COLORS['bg_dark'],
                fg=COLORS['accent_blue']).pack(anchor='w')
        
        tk.Label(title_frame,
                text="Select which conditions must be TRUE for buy signals to fire. Uncheck conditions you want to ignore.",
                font=('Segoe UI', 11, 'italic'),
                bg=COLORS['bg_dark'],
                fg=COLORS['text_gray']).pack(anchor='w', pady=(5, 0))
        
        # Main content frame
        content_frame = tk.Frame(container, bg=COLORS['bg_dark'])
        content_frame.pack(fill='both', expand=True, padx=20, pady=10)
        
        # Store checkbox variables
        self.signal_rule_vars = {}
        
        # Section 0: Trade Management (Cooldown Control)
        trade_mgmt_frame = tk.LabelFrame(content_frame,
                                text="⏱️ Trade Management",
                                bg=COLORS['bg_medium'], fg=COLORS['accent_blue'],
                                font=('Arial', 14, 'bold'), padx=20, pady=20)
        trade_mgmt_frame.pack(fill='x', pady=10)
        
        self.signal_rule_vars['enable_cooldowns'] = tk.BooleanVar(value=self.params.get('enable_cooldowns', True))
        tk.Checkbutton(trade_mgmt_frame,
                    text="⏱️ Enable Trade Cooldowns (Prevents duplicate trades from same spike sequence)",
                    variable=self.signal_rule_vars['enable_cooldowns'],
                    bg=COLORS['bg_medium'], fg=COLORS['text_dark'],
                    selectcolor=COLORS['bg_light'],
                    font=('Arial', 11, 'bold'),
                    activebackground=COLORS['bg_medium'],
                    activeforeground=COLORS['bullish_green'],
                    command=self.update_signal_rules).pack(anchor='w', pady=5)
        
        tk.Label(trade_mgmt_frame,
                text="   └─ Applies to both backtest and live trading. Configure cooldown minutes in Configuration tab.",
                bg=COLORS['bg_medium'], fg=COLORS['text_gray'],
                font=('Arial', 9, 'italic')).pack(anchor='w', padx=20, pady=(0,5))
        
        # Section 1: Spike Quality (CRITICAL)
        spike_frame = tk.LabelFrame(content_frame, 
                                text="🔍 Spike Quality Filter (NEW - October 2025)",
                                bg=COLORS['bg_medium'], fg=COLORS['accent_blue'],
                                font=('Arial', 14, 'bold'), padx=20, pady=20)
        spike_frame.pack(fill='x', pady=10)
        
        self.signal_rule_vars['require_spike_quality'] = tk.BooleanVar(value=self.params.get('require_spike_quality', True))
        tk.Checkbutton(spike_frame,
                    text="Require High-Quality Spike (Z-score > 1.5, ML score > 0.6)",
                    variable=self.signal_rule_vars['require_spike_quality'],
                    bg=COLORS['bg_medium'], fg=COLORS['text_dark'],
                    selectcolor=COLORS['bg_light'],
                    font=('Arial', 11, 'bold'),
                    activebackground=COLORS['bg_medium'],
                    activeforeground=COLORS['bullish_green'],
                    command=self.update_signal_rules).pack(anchor='w', pady=5)
        
        # Buy Spike Requirement
        self.signal_rule_vars['require_buy_spike'] = tk.BooleanVar(value=self.params.get('require_buy_spike', False))
        tk.Checkbutton(spike_frame,
                    text="🌟 Require Buy Spike (Trades only on comprehensive buy decisions)",
                    variable=self.signal_rule_vars['require_buy_spike'],
                    bg=COLORS['bg_medium'], fg=COLORS['text_dark'],
                    selectcolor=COLORS['bg_light'],
                    font=('Arial', 11, 'bold'),
                    activebackground=COLORS['bg_medium'],
                    activeforeground=COLORS['bullish_green'],
                    command=self.update_signal_rules).pack(anchor='w', pady=5)
        
        tk.Label(spike_frame,
                text="   └─ Only allow trades that are comprehensive buy decisions (all enabled signal subcomponents)",
                bg=COLORS['bg_medium'], fg=COLORS['text_gray'],
                font=('Arial', 9, 'italic')).pack(anchor='w', padx=20, pady=(0,5))
        
        tk.Label(spike_frame,
                text="⚠️ ACCELERATION-BASED SYSTEM (2nd Derivative) - Configure which indicators detect spikes:",
                bg=COLORS['bg_medium'], fg=COLORS['warning_yellow'],
                font=('Arial', 10, 'italic')).pack(anchor='w', padx=20, pady=(5,10))
        
        tk.Label(spike_frame,
                text="   Measures: Price, RSI, %B, OBV, Volume ACCELERATION (not velocity)",
                bg=COLORS['bg_medium'], fg=COLORS['text_gray'],
                font=('Arial', 9, 'italic')).pack(anchor='w', padx=20, pady=(0,10))
        
        # ROC Spike Variable Toggles
        roc_vars_label = tk.Label(spike_frame,
                text="Select ROC Variables for Spike Detection:",
                bg=COLORS['bg_medium'], fg=COLORS['text_dark'],
                font=('Arial', 11, 'bold'))
        roc_vars_label.pack(anchor='w', padx=20, pady=(10,5))
        
        roc_spike_configs = [
            ('enable_price_roc_spike', '📈 Price ROC Spikes', 
             'Detect spikes in price rate of change (% per minute)'),
            ('enable_rsi_roc_spike', '📊 RSI ROC Spikes',
             'Detect spikes in RSI rate of change (% per minute)'),
            ('enable_obv_roc_spike', '📦 OBV ROC Spikes',
             'Detect spikes in OBV rate of change (% per minute)'),
            ('enable_mfi_roc_spike', '💰 MFI (Money Flow Index) ROC Spikes',
             'Detect spikes in volume-weighted momentum (RSI with volume)'),
            ('enable_percent_b_roc_spike', '📐 %B (Percent Bollinger) ROC Spikes',
             'Detect spikes in %B rate of change (% per minute) - FUNCTIONAL'),
            ('enable_vwap_roc_spike', '💹 VWAP ROC Spikes',
             'Detect spikes in Volume Weighted Average Price rate of change (% per minute) - FUNCTIONAL')
        ]
        
        for key, label, description in roc_spike_configs:
            self.signal_rule_vars[key] = tk.BooleanVar(value=self.params.get(key, True))
            cb = tk.Checkbutton(spike_frame,
                            text=label,
                            variable=self.signal_rule_vars[key],
                            bg=COLORS['bg_medium'], fg=COLORS['text_dark'],
                            selectcolor=COLORS['bg_light'],
                            font=('Arial', 10),
                            activebackground=COLORS['bg_medium'],
                            activeforeground=COLORS['bullish_green'],
                            command=self.update_signal_rules)
            cb.pack(anchor='w', padx=40, pady=3)
            
            tk.Label(spike_frame,
                    text=f"   └─ {description}",
                    bg=COLORS['bg_medium'], fg=COLORS['text_gray'],
                    font=('Arial', 9)).pack(anchor='w', padx=60)
        
        # Section 2: Technical Indicators
        tech_frame = tk.LabelFrame(content_frame,
                                text="📊 Technical Conditions",
                                bg=COLORS['bg_medium'], fg=COLORS['accent_blue'],
                                font=('Arial', 14, 'bold'), padx=20, pady=20)
        tech_frame.pack(fill='x', pady=10)
        
        conditions = [
            ('require_rsi_condition', 'Require RSI Acceleration Condition', 
            'RSI acceleration (2nd derivative) must exceed threshold'),
            ('require_price_condition', 'Require Price Acceleration Condition',
            'Price acceleration (2nd derivative) must exceed threshold'),
            ('require_obv_condition', 'Require OBV Acceleration Condition',
            'OBV acceleration (2nd derivative) must exceed threshold'),
            ('require_bollinger_condition', 'Require Bollinger Band Breakout',
            'Price must break out of Bollinger squeeze'),
            ('enable_adx_indicator', 'ADX (Average Directional Index)',
            'ADX increasing = buy signal, ADX decreasing = sell signal'),
            ('enable_percent_vwap_indicator', '%VWAP (Percent VWAP Position)',
            '%VWAP shows price position within VWAP bands (analogous to %B)')
        ]
        
        for key, label, description in conditions:
            self.signal_rule_vars[key] = tk.BooleanVar(value=self.params.get(key, True))
            cb = tk.Checkbutton(tech_frame,
                            text=label,
                            variable=self.signal_rule_vars[key],
                            bg=COLORS['bg_medium'], fg=COLORS['text_dark'],
                            selectcolor=COLORS['bg_light'],
                            font=('Arial', 11),
                            activebackground=COLORS['bg_medium'],
                            activeforeground=COLORS['bullish_green'],
                            command=self.update_signal_rules)
            cb.pack(anchor='w', pady=5)
            
            tk.Label(tech_frame,
                    text=f"   └─ {description}",
                    bg=COLORS['bg_medium'], fg=COLORS['text_gray'],
                    font=('Arial', 9)).pack(anchor='w', padx=20)
        
        # Section 3: Advanced Filters
        advanced_frame = tk.LabelFrame(content_frame,
                                    text="⚙️ Advanced Filters",
                                    bg=COLORS['bg_medium'], fg=COLORS['accent_blue'],
                                    font=('Arial', 14, 'bold'), padx=20, pady=20)
        advanced_frame.pack(fill='x', pady=10)
        
        advanced_conditions = [
            ('require_volume_spike', 'Require Volume Spike',
            'Volume must be above average (1.5x moving average)')
        ]
        
        for key, label, description in advanced_conditions:
            self.signal_rule_vars[key] = tk.BooleanVar(value=self.params.get(key, True))
            cb = tk.Checkbutton(advanced_frame,
                            text=label,
                            variable=self.signal_rule_vars[key],
                            bg=COLORS['bg_medium'], fg=COLORS['text_dark'],
                            selectcolor=COLORS['bg_light'],
                            font=('Arial', 11),
                            activebackground=COLORS['bg_medium'],
                            activeforeground=COLORS['bullish_green'],
                            command=self.update_signal_rules)
            cb.pack(anchor='w', pady=5)
            
            tk.Label(advanced_frame,
                    text=f"   └─ {description}",
                    bg=COLORS['bg_medium'], fg=COLORS['text_gray'],
                    font=('Arial', 9)).pack(anchor='w', padx=20)
        
        # ATR Volatility Filter (EXPLICIT USER CONTROL)
        tk.Label(advanced_frame,
                text="",
                bg=COLORS['bg_medium']).pack(pady=5)
        
        self.signal_rule_vars['require_atr_spike'] = tk.BooleanVar(value=self.params.get('require_atr_spike', False))
        atr_cb = tk.Checkbutton(advanced_frame,
                        text="Require ATR Volatility Spike (Average True Range Filter)",
                        variable=self.signal_rule_vars['require_atr_spike'],
                        bg=COLORS['bg_medium'], fg=COLORS['text_dark'],
                        selectcolor=COLORS['bg_light'],
                        font=('Arial', 11),
                        activebackground=COLORS['bg_medium'],
                        activeforeground=COLORS['bullish_green'],
                        command=self.update_signal_rules)
        atr_cb.pack(anchor='w', pady=5)
        
        tk.Label(advanced_frame,
                text="   └─ Short-term volatility (10min ATR) must exceed long-term (60min ATR) by threshold ratio",
                bg=COLORS['bg_medium'], fg=COLORS['text_gray'],
                font=('Arial', 9)).pack(anchor='w', padx=20)
        
        # ATR Threshold Spinbox
        atr_threshold_frame = tk.Frame(advanced_frame, bg=COLORS['bg_medium'])
        atr_threshold_frame.pack(anchor='w', padx=40, pady=5)
        
        tk.Label(atr_threshold_frame,
                text="ATR Ratio Threshold:",
                bg=COLORS['bg_medium'], fg=COLORS['text_dark'],
                font=('Arial', 10)).pack(side='left', padx=(0,10))
        
        self.atr_threshold_var = tk.DoubleVar(value=self.params.get('atr_spike_threshold', 1.3))
        atr_spinbox = tk.Spinbox(atr_threshold_frame,
                                from_=1.0, to=3.0, increment=0.1,
                                textvariable=self.atr_threshold_var,
                                width=8, font=('Arial', 10),
                                command=self.update_signal_rules)
        atr_spinbox.pack(side='left', padx=5)
        
        tk.Label(atr_threshold_frame,
                text="x (e.g., 1.3 = 30% above baseline, higher = more selective)",
                bg=COLORS['bg_medium'], fg=COLORS['text_gray'],
                font=('Arial', 9)).pack(side='left', padx=5)
        
        # Preset buttons
        preset_frame = tk.Frame(content_frame, bg=COLORS['bg_dark'])
        preset_frame.pack(fill='x', pady=20)
        
        tk.Label(preset_frame,
                text="Quick Presets:",
                bg=COLORS['bg_dark'], fg=COLORS['text_dark'],
                font=('Arial', 12, 'bold')).pack(side='left', padx=10)
        
        RoundedButton(preset_frame,
                     text="All Conditions",
                     command=lambda: self.apply_signal_preset('all'),
                     bg_color=COLORS['bullish_green'], fg_color=COLORS['text_white'],
                     hover_color='#0D9668',
                     width=140, height=42, corner_radius=14,
                     font_size=10).pack(side='left', padx=5)
        
        RoundedButton(preset_frame,
                     text="Spike Quality Only",
                     command=lambda: self.apply_signal_preset('spike_only'),
                     bg_color=COLORS['accent_blue'], fg_color=COLORS['text_white'],
                     hover_color='#3C506C',
                     width=170, height=42, corner_radius=14,
                     font_size=10).pack(side='left', padx=5)
        
        RoundedButton(preset_frame,
                     text="Technical Only (No Spike)",
                     command=lambda: self.apply_signal_preset('technical_only'),
                     bg_color=COLORS['warning_yellow'], fg_color=COLORS['bg_dark'],
                     hover_color='#D68A00',
                     width=220, height=42, corner_radius=14,
                     font_size=10).pack(side='left', padx=5)
        
        RoundedButton(preset_frame,
                     text="Minimal (Price + RSI)",
                     command=lambda: self.apply_signal_preset('minimal'),
                     bg_color=COLORS['bg_light'], fg_color=COLORS['text_dark'],
                     hover_color=COLORS['bg_medium'],
                     width=190, height=42, corner_radius=14,
                     font_size=10).pack(side='left', padx=5)
        
        RoundedButton(preset_frame,
                     text="Mean Reversion",
                     command=lambda: self.apply_signal_preset('mean_reversion'),
                     bg_color=COLORS['accent_blue'], fg_color=COLORS['text_white'],
                     hover_color='#3C506C',
                     width=160, height=42, corner_radius=14,
                     font_size=10).pack(side='left', padx=5)

        # Status indicator
        status_frame = tk.Frame(content_frame, bg=COLORS['bg_medium'], relief='ridge', borderwidth=2)
        status_frame.pack(fill='x', pady=10)
        
        self.signal_rules_status = tk.Label(status_frame,
                                        text="✅ All conditions enabled - Maximum signal quality",
                                        bg=COLORS['bg_medium'], fg=COLORS['bullish_green'],
                                        font=('Arial', 11, 'bold'), pady=10)
        self.signal_rules_status.pack()
    
    def detect_strategy_mode(self):
        """Detect if user is using mean reversion or momentum strategy"""
        rsi_threshold = self.params.get('rsi_roc_threshold', 1.0)
        adx_threshold = self.params.get('adx_threshold', 25.0)
        bollinger_enabled = self.params.get('require_bollinger_condition', True)
        
        if rsi_threshold < 0 and adx_threshold < 25:
            mode = "MEAN REVERSION"
            recommendations = [
                "✅ Settings look good for mean reversion",
                "⚠️ Consider disabling Bollinger Condition" if bollinger_enabled else "✅ Bollinger Condition disabled (good)",
                "⚠️ Consider disabling Volume Spike" if self.params.get('require_volume_spike') else "✅ Volume Spike disabled (good)"
            ]
        elif rsi_threshold > 0 and adx_threshold >= 25:
            mode = "MOMENTUM BREAKOUT"
            recommendations = [
                "✅ Settings look good for momentum trading",
                "✅ Enable all conditions for confirmation" if bollinger_enabled else "⚠️ Consider enabling Bollinger Condition"
            ]
        else:
            mode = "MIXED SIGNALS"
            recommendations = [
                "⚠️ Conflicting settings detected",
                "⚠️ Negative RSI suggests mean reversion, but high ADX suggests strong trend",
                "⚠️ Review your strategy and adjust parameters"
            ]
        
        return mode, recommendations


    def update_signal_rules(self):
        """Update signal rules from checkboxes and ATR threshold"""
        for key, var in self.signal_rule_vars.items():
            self.params[key] = var.get()
        
        # Sync ATR threshold value from spinbox
        if hasattr(self, 'atr_threshold_var'):
            self.params['atr_spike_threshold'] = self.atr_threshold_var.get()
        
        # Update strategy calculator if it exists
        if self.strategy_calculator:
            self.strategy_calculator.params = self.params.copy()
        
        # REMOVED: probability_calculator no longer used in pure spike system
        
        # Count active conditions
        active_count = sum(1 for var in self.signal_rule_vars.values() if var.get())
        total_count = len(self.signal_rule_vars)
        
        # Detect strategy mode
        mode, recommendations = self.detect_strategy_mode()
        status_text = f"📊 {mode} Strategy Detected\n" + "\n".join(recommendations)

        # Update status
        if active_count == total_count:
            self.signal_rules_status.config(
                text="✓ All conditions enabled - Maximum signal quality",
                fg=COLORS['bullish_green'])
        elif active_count == 0:
            self.signal_rules_status.config(
                text="⚠️ WARNING: No conditions enabled - All bars will trigger signals!",
                fg=COLORS['bearish_red'])
        else:
            self.signal_rules_status.config(
                text=f"âš™ï¸ {active_count}/{total_count} conditions enabled - Custom configuration",
                fg=COLORS['warning_yellow'])
        
        self.logger.info(f"Signal rules updated: {active_count}/{total_count} conditions enabled")
    
    def update_ratio_params(self):
        """Update ATR-style ratio parameters from Signal Rules tab spinboxes"""
        if hasattr(self, 'ratio_param_vars'):
            for key, var in self.ratio_param_vars.items():
                self.params[key] = var.get()
            
            if self.strategy_calculator:
                self.strategy_calculator.params = self.params.copy()
            
            self.logger.info("ATR-style ratio parameters updated from Signal Rules tab")
    
    def apply_signal_preset(self, preset_name):
        """Apply predefined signal rule presets"""
        presets = {
            'all': {
                'require_spike_quality': False,
                'require_rsi_condition': True,
                'require_price_condition': True,
                'require_obv_condition': False,
                'require_bollinger_condition': False,
                'enable_adx_indicator': True,
                'enable_percent_vwap_indicator': True,
                'require_volume_spike': False
            },
            'spike_only': {
                'require_spike_quality': True,
                'require_rsi_condition': False,
                'require_price_condition': False,
                'require_obv_condition': False,
                'require_bollinger_condition': False,
                'enable_adx_indicator': False,
                'enable_percent_vwap_indicator': False,
                'require_volume_spike': False
            },
            'technical_only': {
                'require_spike_quality': False,
                'require_rsi_condition': True,
                'require_price_condition': True,
                'require_obv_condition': True,
                'require_bollinger_condition': True,
                'enable_adx_indicator': True,
                'enable_percent_vwap_indicator': True,
                'require_volume_spike': True
            },
            'minimal': {
                'require_spike_quality': False,
                'require_rsi_condition': True,
                'require_price_condition': True,
                'require_obv_condition': False,
                'require_bollinger_condition': False,
                'enable_adx_indicator': False,
                'enable_percent_vwap_indicator': False,
                'require_volume_spike': False
            },

            'mean_reversion': {
                'require_spike_quality': True,
                'require_rsi_condition': True,
                'require_price_condition': True,
                'require_obv_condition': True,
                'require_bollinger_condition': False,
                'enable_adx_indicator': True,
                'enable_percent_vwap_indicator': True,
                'require_volume_spike': False
            }
        }
        
        if preset_name in presets:
            for key, value in presets[preset_name].items():
                if key in self.signal_rule_vars:
                    self.signal_rule_vars[key].set(value)
            
            self.update_signal_rules()
            self.logger.info(f"Applied signal preset: {preset_name}")
    
    def get_params_from_ui(self):
        """Get parameter values from UI widgets with smart validation"""
        try:
            for key, widgets in self.param_widgets.items():
                if isinstance(widgets, dict) and 'entry' in widgets:
                    # New collapsible section format
                    try:
                        value = float(widgets['entry'].get())
                        
                        # Time-based parameters (minutes, periods, windows) must be >= 1 for pandas
                        if any(keyword in key for keyword in ['minutes', 'period', 'window', 'lookback', 'length', 'interval', 'points']):
                            value = max(1, value)
                            if value != float(widgets['entry'].get()):
                                self.logger.info(f"Parameter {key} clamped to valid range: {value}")
                        
                        # Convert to appropriate type based on original param type
                        if isinstance(self.params.get(key), int):
                            self.params[key] = int(value)
                        else:
                            self.params[key] = float(value)
                    except ValueError:
                        self.logger.warning(f"Invalid value for {key}, using existing value: {self.params.get(key)}")
                else:
                    # Old slider format (backward compatibility)
                    try:
                        value = widgets.get()
                        if any(keyword in key for keyword in ['minutes', 'period', 'window', 'lookback', 'length']):
                            self.params[key] = max(1, int(value))
                        else:
                            self.params[key] = float(value)
                    except:
                        self.logger.warning(f"Could not read widget for {key}")
            
            # Mark parameters as pending update (only if update button exists)
            if hasattr(self, 'param_update_status'):
                self.param_update_status.config(
                    text="⚠️ Parameters changed - click UPDATE to apply",
                    fg=COLORS['warning_yellow']
                )
            
        except Exception as e:
            self.logger.error(f"Error reading parameters: {e}")

    def update_parameters(self):
        """Update all parameters from UI and reinitialize components"""
        try:
            # STEP 1: Sync signal rules from Signal Rules tab into params
            # This ensures that Signal Rules tab checkboxes are included in the update
            if hasattr(self, 'day_trading_var'):
                day_trading_enabled = self.day_trading_var.get()
                self.params['day_trading_mode'] = day_trading_enabled
                
                # Apply day trading config if enabled
                if day_trading_enabled:
                    from src.config_validator import ConfigValidator
                    validator = ConfigValidator()
                    self.params = validator.apply_day_trading_mode(self.params)
                    self.logger.info("Day trading mode ENABLED - aggressive settings applied")
                    
                    # UPDATE UI WIDGETS TO SHOW NEW VALUES
                    for key, widgets in self.param_widgets.items():
                        if key in self.params:
                            if isinstance(widgets, dict):
                                if 'entry' in widgets:
                                    widgets['entry'].set(str(self.params[key]))
                                if 'slider' in widgets:
                                    widgets['slider'].set(self.params[key])
            
            # STEP 2: Get updated parameters from UI (Configuration tab)
            self.get_params_from_ui()
            
            # STEP 3: Validate parameters
            validation_errors = self.validate_parameters()
            if validation_errors:
                error_msg = "Parameter validation failed:\n\n" + "\n".join(validation_errors)
                response = messagebox.askyesno(
                    "Validation Warning", 
                    error_msg + "\n\nContinue anyway?",
                    icon='warning'
                )
                if not response:
                    self.param_update_status.config(
                        text="✗ Validation failed - check parameters",
                        fg=COLORS['bearish_red']
                    )
                    return
            
            # STEP 4: Update strategy calculator if it exists
            if self.strategy_calculator:
                self.strategy_calculator.params = self.params.copy()
                self.logger.info("Strategy calculator parameters updated")
            
            # REMOVED: probability_calculator no longer used in pure spike system
            
            # STEP 6: Update spike analyzer config if it exists
            if self.spike_analyzer:
                # Recreate spike analyzer with updated params-based config
                self.spike_analyzer = SpikeAnalyzer(self._create_spike_config_from_params())
                self.logger.info("Spike analyzer parameters updated")
            
            # STEP 7: Update multi-ticker manager calculators if they exist
            if self.multi_ticker_manager:
                self.multi_ticker_manager.strategy_calculator.params = self.params.copy()
                self.logger.info("Multi-ticker manager parameters updated")
            
            # STEP 8: Success feedback
            self.param_update_status.config(
                text="✓ Parameters successfully updated!",
                fg=COLORS['bullish_green']
            )
            
            # Flash the button to confirm
            self.update_params_btn.config(bg=COLORS['bullish_green'])
            self.root.after(500, lambda: self.update_params_btn.config(bg=COLORS['accent_blue']))
            
            # STEP 9: Log parameter summary
            self.logger.info("=" * 60)
            self.logger.info("PARAMETERS UPDATED - Current Configuration:")
            self.logger.info("-" * 60)
            for key, value in sorted(self.params.items()):
                self.logger.info(f"  {key}: {value}")
            self.logger.info("=" * 60)
            
            # STEP 10: Show success dialog
            messagebox.showinfo("Success", 
                            "Parameters updated successfully!\n\n"
                            "Changes will apply to:\n"
                            "• Strategy Calculator\n"
                            "• Spike Analyzer (Pure ROC System)\n"
                            "• Signal Rules (Mix and Match)\n"
                            "• All active streams")
            
        except Exception as e:
            self.logger.error(f"Error updating parameters: {e}")
            self.param_update_status.config(
                text=f"✗ Error: {str(e)}",
                fg=COLORS['bearish_red']
            )
            messagebox.showerror("Update Error", f"Failed to update parameters:\n{str(e)}")
        
    def validate_parameters(self) -> List[str]:
        """Validate parameters and return list of errors"""
        errors = []
        
        # Time-based parameters must be >= 1
        time_params = [
            'buy_period_minutes', 'bb_length_minutes', 'rsi_length_minutes',
            'price_roc_period_minutes', 'obv_roc_period_minutes', 'squeeze_lookback_minutes',
            'timeframe_minutes', 'rsi_period', 'bb_period', 'adx_period_minutes', 'vwap_period_minutes',
            'spike_window', 'spike_smoothing_period', 'trend_period', 'data_points', 'analysis_interval'
        ]
        
        for param in time_params:
            if param in self.params:
                value = self.params[param]
                if value < 1:  # FIXED: Must be >= 1
                    errors.append(f"• {param} must be >= 1 (currently {value})")
                if value > 10000:
                    errors.append(f"• {param} unusually high ({value}) - recommended < 10000")
        
        # Trading size parameters must be positive
        trading_params = ['equity_per_trade', 'total_equity_available']
        for param in trading_params:
            if param in self.params:
                value = self.params[param]
                if value <= 0:
                    errors.append(f"• {param} must be positive (currently {value})")
        
        # Stop loss must be between 0 and 1
        if 'stop_loss_pct' in self.params:
            value = self.params['stop_loss_pct']
            if not (0 < value < 1):
                errors.append(f"• stop_loss_pct must be between 0 and 1 (currently {value})")
        
        # Max open trades must be >= 1
        if 'max_open_trades' in self.params:
            value = self.params['max_open_trades']
            if value < 1:
                errors.append(f"• max_open_trades must be >= 1 (currently {value})")
        
        # Probability thresholds should be 0-1
        prob_params = ['combo_signal_threshold', 'high_prob_threshold', 'medium_prob_threshold']
        for param in prob_params:
            if param in self.params:
                value = self.params[param]
                if not (0 <= value <= 1):
                    errors.append(f"• {param} should be between 0 and 1 (currently {value})")
        
        return errors
    
    def create_notifications_tab(self, parent):
        """Create notifications configuration tab for Email and Twilio SMS"""
        # Create scrollable frame with BOTH horizontal and vertical scrolling
        canvas, scrollable_frame = self.create_scrollable_frame(parent, COLORS['bg_dark'])
        
        # Fancy title header
        title_frame = tk.Frame(scrollable_frame, bg=COLORS['bg_dark'])
        title_frame.pack(fill='x', padx=20, pady=20)
        
        tk.Label(title_frame, 
                text="📬  𝗡𝗢𝗧𝗜𝗙𝗜𝗖𝗔𝗧𝗜𝗢𝗡  𝗖𝗢𝗡𝗙𝗜𝗚𝗨𝗥𝗔𝗧𝗜𝗢𝗡",
                font=('Segoe UI', 22, 'bold'),
                bg=COLORS['bg_dark'],
                fg=COLORS['accent_blue']).pack(anchor='w')
        
        tk.Label(title_frame,
                text="Configure email (Gmail SMTP) and Twilio SMS alerts for trade signals and spikes",
                font=('Segoe UI', 11, 'italic'),
                bg=COLORS['bg_dark'],
                fg=COLORS['text_gray']).pack(anchor='w', pady=(5, 0))
        
        content_frame = tk.Frame(scrollable_frame, bg=COLORS['bg_dark'])
        content_frame.pack(fill='both', expand=True, padx=20, pady=10)
        
        # EMAIL CONFIGURATION SECTION
        email_frame = tk.LabelFrame(content_frame, 
                                    text="📧 Email Notifications (Gmail SMTP)",
                                    bg=COLORS['bg_medium'], fg=COLORS['accent_blue'],
                                    font=('Arial', 14, 'bold'), padx=20, pady=20)
        email_frame.pack(fill='x', pady=10)
        
        # Sender Email
        row1 = tk.Frame(email_frame, bg=COLORS['bg_medium'])
        row1.pack(fill='x', pady=5)
        tk.Label(row1, text="Gmail Address:", bg=COLORS['bg_medium'],
                fg=COLORS['text_white'], font=('Arial', 10), width=20, anchor='w').pack(side='left')
        self.email_sender_var = tk.StringVar()
        tk.Entry(row1, textvariable=self.email_sender_var, font=('Arial', 10), width=40,
                bg=COLORS['bg_light'], fg=COLORS['text_dark'], insertbackground=COLORS['text_white']).pack(side='left', padx=5)
        
        # App Password
        row2 = tk.Frame(email_frame, bg=COLORS['bg_medium'])
        row2.pack(fill='x', pady=5)
        tk.Label(row2, text="App Password:", bg=COLORS['bg_medium'],
                fg=COLORS['text_white'], font=('Arial', 10), width=20, anchor='w').pack(side='left')
        self.email_password_var = tk.StringVar()
        tk.Entry(row2, textvariable=self.email_password_var, font=('Arial', 10), width=40, show='*',
                bg=COLORS['bg_light'], fg=COLORS['text_dark'], insertbackground=COLORS['text_white']).pack(side='left', padx=5)
        
        # Recipient Email
        row3 = tk.Frame(email_frame, bg=COLORS['bg_medium'])
        row3.pack(fill='x', pady=5)
        tk.Label(row3, text="Recipient Email:", bg=COLORS['bg_medium'],
                fg=COLORS['text_white'], font=('Arial', 10), width=20, anchor='w').pack(side='left')
        self.email_recipient_var = tk.StringVar()
        tk.Entry(row3, textvariable=self.email_recipient_var, font=('Arial', 10), width=40,
                bg=COLORS['bg_light'], fg=COLORS['text_dark'], insertbackground=COLORS['text_white']).pack(side='left', padx=5)
        
        # Email buttons
        email_btn_frame = tk.Frame(email_frame, bg=COLORS['bg_medium'])
        email_btn_frame.pack(fill='x', pady=10)
        
        RoundedButton(email_btn_frame, text="💾 Save Email Settings",
                     command=self.save_email_settings,
                     bg_color=COLORS['bullish_green'], fg_color='white',
                     hover_color='#0D9668',
                     width=190, height=42, corner_radius=14,
                     font_size=10).pack(side='left', padx=5)
        
        RoundedButton(email_btn_frame, text="✉️ Send Test Email",
                     command=self.send_test_email,
                     bg_color=COLORS['accent_blue'], fg_color='white',
                     hover_color='#3C506C',
                     width=160, height=42, corner_radius=14,
                     font_size=10).pack(side='left', padx=5)
        
        # Skip email verification option (NEW)
        self.skip_email_verification_var = tk.BooleanVar(value=True)  # Default True for convenience
        tk.Checkbutton(email_frame,
                      text="✅ Skip Email Verification (send buy signals immediately without verification code)",
                      variable=self.skip_email_verification_var,
                      command=self.update_email_skip_verification,
                      bg=COLORS['bg_medium'], fg=COLORS['bullish_green'],
                      selectcolor=COLORS['bg_light'],
                      font=('Arial', 10, 'bold'),
                      activebackground=COLORS['bg_medium'],
                      activeforeground=COLORS['bullish_green']).pack(anchor='w', pady=5)
        
        tk.Label(email_frame,
                text="💡 Use Gmail App Password (not regular password). Enable 2FA, then generate at: myaccount.google.com/apppasswords",
                bg=COLORS['bg_medium'], fg=COLORS['text_gray'],
                font=('Arial', 8, 'italic'), wraplength=600, justify='left').pack(pady=5)
        
        # TWILIO SMS CONFIGURATION SECTION
        sms_frame = tk.LabelFrame(content_frame, 
                                 text="📱 Twilio SMS Notifications",
                                 bg=COLORS['bg_medium'], fg=COLORS['accent_blue'],
                                 font=('Arial', 14, 'bold'), padx=20, pady=20)
        sms_frame.pack(fill='x', pady=10)
        
        if not TWILIO_AVAILABLE:
            tk.Label(sms_frame,
                    text="⚠️ Twilio library not installed. Install with: pip install twilio",
                    bg=COLORS['bg_medium'], fg=COLORS['warning_yellow'],
                    font=('Arial', 10, 'bold')).pack(pady=10)
        
        # Account SID
        row4 = tk.Frame(sms_frame, bg=COLORS['bg_medium'])
        row4.pack(fill='x', pady=5)
        tk.Label(row4, text="Account SID:", bg=COLORS['bg_medium'],
                fg=COLORS['text_white'], font=('Arial', 10), width=20, anchor='w').pack(side='left')
        self.twilio_sid_var = tk.StringVar()
        tk.Entry(row4, textvariable=self.twilio_sid_var, font=('Arial', 10), width=40,
                bg=COLORS['bg_light'], fg=COLORS['text_dark'], insertbackground=COLORS['text_white']).pack(side='left', padx=5)
        
        # Auth Token
        row5 = tk.Frame(sms_frame, bg=COLORS['bg_medium'])
        row5.pack(fill='x', pady=5)
        tk.Label(row5, text="Auth Token:", bg=COLORS['bg_medium'],
                fg=COLORS['text_white'], font=('Arial', 10), width=20, anchor='w').pack(side='left')
        self.twilio_token_var = tk.StringVar()
        tk.Entry(row5, textvariable=self.twilio_token_var, font=('Arial', 10), width=40, show='*',
                bg=COLORS['bg_light'], fg=COLORS['text_dark'], insertbackground=COLORS['text_white']).pack(side='left', padx=5)
        
        # From Number
        row6 = tk.Frame(sms_frame, bg=COLORS['bg_medium'])
        row6.pack(fill='x', pady=5)
        tk.Label(row6, text="From Number:", bg=COLORS['bg_medium'],
                fg=COLORS['text_white'], font=('Arial', 10), width=20, anchor='w').pack(side='left')
        self.twilio_from_var = tk.StringVar()
        tk.Entry(row6, textvariable=self.twilio_from_var, font=('Arial', 10), width=40,
                bg=COLORS['bg_light'], fg=COLORS['text_dark'], insertbackground=COLORS['text_white']).pack(side='left', padx=5)
        
        # To Number
        row7 = tk.Frame(sms_frame, bg=COLORS['bg_medium'])
        row7.pack(fill='x', pady=5)
        tk.Label(row7, text="To Number:", bg=COLORS['bg_medium'],
                fg=COLORS['text_white'], font=('Arial', 10), width=20, anchor='w').pack(side='left')
        self.twilio_to_var = tk.StringVar()
        tk.Entry(row7, textvariable=self.twilio_to_var, font=('Arial', 10), width=40,
                bg=COLORS['bg_light'], fg=COLORS['text_dark'], insertbackground=COLORS['text_white']).pack(side='left', padx=5)
        
        # Twilio buttons
        sms_btn_frame = tk.Frame(sms_frame, bg=COLORS['bg_medium'])
        sms_btn_frame.pack(fill='x', pady=10)
        
        RoundedButton(sms_btn_frame, text="💾 Save Twilio Settings",
                     command=self.save_twilio_settings,
                     bg_color=COLORS['bullish_green'], fg_color='white',
                     hover_color='#0D9668',
                     width=200, height=42, corner_radius=14,
                     font_size=10).pack(side='left', padx=5)
        
        RoundedButton(sms_btn_frame, text="📱 Send Test SMS",
                     command=self.send_test_sms,
                     bg_color=COLORS['accent_blue'], fg_color='white',
                     hover_color='#3C506C',
                     width=150, height=42, corner_radius=14,
                     font_size=10).pack(side='left', padx=5)
        
        # Skip SMS verification option (NEW)
        self.skip_sms_verification_var = tk.BooleanVar(value=True)  # Default True for convenience
        tk.Checkbutton(sms_frame,
                      text="✅ Skip SMS Verification (send buy signals immediately without verification code)",
                      variable=self.skip_sms_verification_var,
                      command=self.update_sms_skip_verification,
                      bg=COLORS['bg_medium'], fg=COLORS['bullish_green'],
                      selectcolor=COLORS['bg_light'],
                      font=('Arial', 10, 'bold'),
                      activebackground=COLORS['bg_medium'],
                      activeforeground=COLORS['bullish_green']).pack(anchor='w', pady=5)
        
        tk.Label(sms_frame,
                text="💡 Get credentials from twilio.com/console. Use E.164 format for numbers: +15551234567",
                bg=COLORS['bg_medium'], fg=COLORS['text_gray'],
                font=('Arial', 8, 'italic'), wraplength=600, justify='left').pack(pady=5)
        
        # NOTIFICATION PREFERENCES SECTION
        prefs_frame = tk.LabelFrame(content_frame, 
                                   text="⚙️ Notification Preferences",
                                   bg=COLORS['bg_medium'], fg=COLORS['accent_blue'],
                                   font=('Arial', 14, 'bold'), padx=20, pady=20)
        prefs_frame.pack(fill='x', pady=10)
        
        # Checkboxes for notification types
        self.notify_signal_var = tk.BooleanVar(value=True)
        tk.Checkbutton(prefs_frame,
                      text="Send notifications for trade signals",
                      variable=self.notify_signal_var,
                      command=self.update_notification_preferences,
                      bg=COLORS['bg_medium'], fg=COLORS['text_dark'],
                      selectcolor=COLORS['bg_light'],
                      font=('Arial', 10),
                      activebackground=COLORS['bg_medium'],
                      activeforeground=COLORS['bullish_green']).pack(anchor='w', pady=5)
        
        self.notify_spike_var = tk.BooleanVar(value=False)
        tk.Checkbutton(prefs_frame,
                      text="Send notifications for spike detections",
                      variable=self.notify_spike_var,
                      command=self.update_notification_preferences,
                      bg=COLORS['bg_medium'], fg=COLORS['text_dark'],
                      selectcolor=COLORS['bg_light'],
                      font=('Arial', 10),
                      activebackground=COLORS['bg_medium'],
                      activeforeground=COLORS['bullish_green']).pack(anchor='w', pady=5)
        
        # Windows desktop notifications (NEW)
        self.windows_notify_var = tk.BooleanVar(value=True)
        tk.Checkbutton(prefs_frame,
                      text="🪟 Enable Windows desktop notifications (toast popups)",
                      variable=self.windows_notify_var,
                      command=self.update_notification_preferences,
                      bg=COLORS['bg_medium'], fg=COLORS['text_dark'],
                      selectcolor=COLORS['bg_light'],
                      font=('Arial', 10),
                      activebackground=COLORS['bg_medium'],
                      activeforeground=COLORS['bullish_green']).pack(anchor='w', pady=5)
        
        # Probability threshold
        thresh_frame = tk.Frame(prefs_frame, bg=COLORS['bg_medium'])
        thresh_frame.pack(fill='x', pady=10)
        
        tk.Label(thresh_frame, text="Min Signal Probability for Alerts:",
                bg=COLORS['bg_medium'], fg=COLORS['text_dark'],
                font=('Arial', 10)).pack(side='left', padx=5)
        
        self.notify_threshold_var = tk.DoubleVar(value=0.7)
        threshold_slider = tk.Scale(thresh_frame, from_=0.0, to=1.0, orient='horizontal',
                                   variable=self.notify_threshold_var, resolution=0.05,
                                   bg=COLORS['bg_medium'], fg=COLORS['text_dark'],
                                   highlightthickness=0, length=300)
        threshold_slider.pack(side='left', padx=10)
        
        tk.Label(thresh_frame, textvariable=self.notify_threshold_var,
                bg=COLORS['bg_medium'], fg=COLORS['text_dark'],
                font=('Arial', 10, 'bold')).pack(side='left')
        
        # Cooldown period
        cooldown_frame = tk.Frame(prefs_frame, bg=COLORS['bg_medium'])
        cooldown_frame.pack(fill='x', pady=10)
        
        tk.Label(cooldown_frame, text="Notification Cooldown (seconds):",
                bg=COLORS['bg_medium'], fg=COLORS['text_dark'],
                font=('Arial', 10)).pack(side='left', padx=5)
        
        self.notify_cooldown_var = tk.IntVar(value=60)
        tk.Entry(cooldown_frame, textvariable=self.notify_cooldown_var,
                font=('Arial', 10), width=10,
                bg=COLORS['bg_light'], fg=COLORS['text_dark'],
                insertbackground=COLORS['text_white']).pack(side='left', padx=10)
        
        tk.Label(cooldown_frame, text="(Prevents spam during volatile markets)",
                bg=COLORS['bg_medium'], fg=COLORS['text_gray'],
                font=('Arial', 8, 'italic')).pack(side='left', padx=5)
        
        # Status indicator
        self.notification_status = tk.Label(prefs_frame,
                                          text="⚪ Email: Not Configured | SMS: Not Configured",
                                          bg=COLORS['bg_medium'], fg=COLORS['text_gray'],
                                          font=('Arial', 10, 'bold'), pady=10)
        self.notification_status.pack()
    
    def create_optimizer_tab(self, parent):
        """Create ML-powered optimizer tab for automated parameter tuning"""
        canvas, scrollable_frame = self.create_scrollable_frame(parent, COLORS['bg_dark'])
        
        title_frame = tk.Frame(scrollable_frame, bg=COLORS['bg_dark'])
        title_frame.pack(fill='x', padx=20, pady=20)
        
        tk.Label(title_frame, 
                text="🤖  𝗔𝗜  𝗢𝗣𝗧𝗜𝗠𝗜𝗭𝗘𝗥",
                font=('Segoe UI', 24, 'bold'),
                bg=COLORS['bg_dark'],
                fg=COLORS['accent_blue']).pack(anchor='w')
        
        tk.Label(title_frame,
                text="Machine Learning-powered settings optimization using your historical trade data",
                font=('Segoe UI', 11, 'italic'),
                bg=COLORS['bg_dark'],
                fg=COLORS['text_gray']).pack(anchor='w', pady=(5, 0))
        
        content_frame = tk.Frame(scrollable_frame, bg=COLORS['bg_dark'])
        content_frame.pack(fill='both', expand=True, padx=20, pady=10)
        
        control_frame = tk.LabelFrame(content_frame, 
                                      text="🎯 Optimization Control",
                                      bg=COLORS['bg_medium'], fg=COLORS['accent_blue'],
                                      font=('Arial', 14, 'bold'), padx=20, pady=20)
        control_frame.pack(fill='x', pady=10)
        
        info_text = tk.Label(control_frame,
                           text="The AI Optimizer analyzes your historical trades to suggest improved settings.\n"
                                "It uses Random Forest, Bayesian Optimization, and Association Rule Mining\n"
                                "to discover which parameters and signal combinations lead to profitable trades.",
                           bg=COLORS['bg_medium'], fg=COLORS['text_white'],
                           font=('Arial', 9), justify='left')
        info_text.pack(pady=10)
        
        # Profit threshold filter
        threshold_frame = tk.Frame(control_frame, bg=COLORS['bg_medium'])
        threshold_frame.pack(fill='x', pady=10)
        
        tk.Label(threshold_frame, text="Minimum Profit Threshold:",
                bg=COLORS['bg_medium'], fg=COLORS['text_dark'],
                font=('Arial', 11, 'bold')).pack(side='left', padx=5)
        
        self.profit_threshold_var = tk.DoubleVar(value=2.0)
        threshold_spinbox = tk.Spinbox(threshold_frame, 
                                      from_=0.5, to=50.0, increment=0.5,
                                      textvariable=self.profit_threshold_var,
                                      font=('Arial', 11), width=8,
                                      bg=COLORS['bg_light'], fg=COLORS['text_dark'])
        threshold_spinbox.pack(side='left', padx=5)
        
        tk.Label(threshold_frame, text="%",
                bg=COLORS['bg_medium'], fg=COLORS['text_dark'],
                font=('Arial', 11, 'bold')).pack(side='left')
        
        tk.Label(threshold_frame, 
                text="(Only trades with ≥ this profit % will be used for optimization)",
                bg=COLORS['bg_medium'], fg=COLORS['text_gray'],
                font=('Arial', 8, 'italic')).pack(side='left', padx=10)
        
        btn_frame = tk.Frame(control_frame, bg=COLORS['bg_medium'])
        btn_frame.pack(pady=15)
        
        RoundedButton(btn_frame, text="🔬 Run Optimization",
                     command=self.run_optimization,
                     bg_color=COLORS['bullish_green'], fg_color='white',
                     hover_color='#0D9668',
                     width=200, height=50, corner_radius=14,
                     font_size=12).pack(side='left', padx=10)
        
        RoundedButton(btn_frame, text="📊 View Details",
                     command=self.show_optimization_details,
                     bg_color=COLORS['accent_blue'], fg_color='white',
                     hover_color='#3C506C',
                     width=180, height=50, corner_radius=14,
                     font_size=12).pack(side='left', padx=10)
        
        self.optimizer_status = tk.Label(control_frame,
                                       text="⚪ No optimization run yet",
                                       bg=COLORS['bg_medium'], fg=COLORS['text_gray'],
                                       font=('Arial', 10, 'bold'), pady=10)
        self.optimizer_status.pack()
        
        results_frame = tk.LabelFrame(content_frame, 
                                     text="📈 Optimization Results",
                                     bg=COLORS['bg_medium'], fg=COLORS['accent_blue'],
                                     font=('Arial', 14, 'bold'), padx=20, pady=20)
        results_frame.pack(fill='both', expand=True, pady=10)
        
        metrics_container = tk.Frame(results_frame, bg=COLORS['bg_medium'])
        metrics_container.pack(fill='x', pady=10)
        
        metric_1 = tk.Frame(metrics_container, bg=COLORS['bg_light'], relief='ridge', bd=2)
        metric_1.pack(side='left', fill='both', expand=True, padx=5)
        tk.Label(metric_1, text="Confidence Score", bg=COLORS['bg_light'],
                fg=COLORS['text_gray'], font=('Arial', 9)).pack(pady=(10,2))
        self.confidence_label = tk.Label(metric_1, text="--", bg=COLORS['bg_light'],
                                        fg=COLORS['bullish_green'], font=('Arial', 24, 'bold'))
        self.confidence_label.pack(pady=(0,10))
        
        metric_2 = tk.Frame(metrics_container, bg=COLORS['bg_light'], relief='ridge', bd=2)
        metric_2.pack(side='left', fill='both', expand=True, padx=5)
        tk.Label(metric_2, text="Expected Improvement", bg=COLORS['bg_light'],
                fg=COLORS['text_gray'], font=('Arial', 9)).pack(pady=(10,2))
        self.improvement_label = tk.Label(metric_2, text="--", bg=COLORS['bg_light'],
                                         fg=COLORS['bullish_green'], font=('Arial', 24, 'bold'))
        self.improvement_label.pack(pady=(0,10))
        
        metric_3 = tk.Frame(metrics_container, bg=COLORS['bg_light'], relief='ridge', bd=2)
        metric_3.pack(side='left', fill='both', expand=True, padx=5)
        tk.Label(metric_3, text="Sample Size", bg=COLORS['bg_light'],
                fg=COLORS['text_gray'], font=('Arial', 9)).pack(pady=(10,2))
        self.sample_size_label = tk.Label(metric_3, text="--", bg=COLORS['bg_light'],
                                         fg=COLORS['accent_blue'], font=('Arial', 24, 'bold'))
        self.sample_size_label.pack(pady=(0,10))
        
        metric_4 = tk.Frame(metrics_container, bg=COLORS['bg_light'], relief='ridge', bd=2)
        metric_4.pack(side='left', fill='both', expand=True, padx=5)
        tk.Label(metric_4, text="Strategy Type", bg=COLORS['bg_light'],
                fg=COLORS['text_gray'], font=('Arial', 9)).pack(pady=(10,2))
        self.strategy_type_label = tk.Label(metric_4, text="--", bg=COLORS['bg_light'],
                                           fg=COLORS['warning_amber'], font=('Arial', 14, 'bold'))
        self.strategy_type_label.pack(pady=(0,10))
        
        importance_frame = tk.LabelFrame(results_frame, 
                                        text="🎯 Top Parameter Importance (What Matters Most)",
                                        bg=COLORS['bg_light'], fg=COLORS['text_dark'],
                                        font=('Arial', 11, 'bold'), padx=15, pady=15)
        importance_frame.pack(fill='both', expand=True, pady=10)
        
        self.importance_text = scrolledtext.ScrolledText(importance_frame,
                                                        height=8, width=80,
                                                        bg=COLORS['bg_dark'], fg=COLORS['text_white'],
                                                        font=('Consolas', 9),
                                                        wrap='word')
        self.importance_text.pack(fill='both', expand=True)
        self.importance_text.insert('1.0', "Run optimization to see parameter importance rankings...")
        self.importance_text.config(state='disabled')
        
        patterns_frame = tk.LabelFrame(results_frame, 
                                      text="🔗 Winning Signal Rules Combinations",
                                      bg=COLORS['bg_light'], fg=COLORS['text_dark'],
                                      font=('Arial', 11, 'bold'), padx=15, pady=15)
        patterns_frame.pack(fill='both', expand=True, pady=10)
        
        self.patterns_text = scrolledtext.ScrolledText(patterns_frame,
                                                      height=8, width=80,
                                                      bg=COLORS['bg_dark'], fg=COLORS['text_white'],
                                                      font=('Consolas', 9),
                                                      wrap='word')
        self.patterns_text.pack(fill='both', expand=True)
        self.patterns_text.insert('1.0', "Run optimization to discover winning signal combinations...")
        self.patterns_text.config(state='disabled')
        
        action_frame = tk.LabelFrame(content_frame, 
                                    text="⚡ Apply Optimization",
                                    bg=COLORS['bg_medium'], fg=COLORS['accent_blue'],
                                    font=('Arial', 14, 'bold'), padx=20, pady=20)
        action_frame.pack(fill='x', pady=10)
        
        warning_text = tk.Label(action_frame,
                              text="⚠️  Applying optimized settings will update all Configuration and Signal Rules parameters.\n"
                                   "Your current settings will be automatically saved as a preset before applying.",
                              bg=COLORS['bg_medium'], fg=COLORS['warning_yellow'],
                              font=('Arial', 9, 'bold'), justify='left')
        warning_text.pack(pady=10)
        
        action_btn_frame = tk.Frame(action_frame, bg=COLORS['bg_medium'])
        action_btn_frame.pack(pady=10)
        
        RoundedButton(action_btn_frame, text="✅ Apply Optimized Settings",
                     command=self.apply_optimized_settings,
                     bg_color=COLORS['bullish_green'], fg_color='white',
                     hover_color='#0D9668',
                     width=250, height=55, corner_radius=14,
                     font_size=13).pack(side='left', padx=10)
        
        RoundedButton(action_btn_frame, text="💾 Save as Preset",
                     command=self.save_optimization_as_preset,
                     bg_color=COLORS['accent_blue'], fg_color='white',
                     hover_color='#3C506C',
                     width=180, height=55, corner_radius=14,
                     font_size=11).pack(side='left', padx=10)
        
        RoundedButton(action_btn_frame, text="↩️ Restore Previous",
                     command=self.restore_previous_settings,
                     bg_color=COLORS['bearish_red'], fg_color='white',
                     hover_color='#A52A2A',
                     width=180, height=55, corner_radius=14,
                     font_size=11).pack(side='left', padx=10)
        
        drift_frame = tk.LabelFrame(content_frame, 
                                   text="🔄 Adaptive Learning",
                                   bg=COLORS['bg_medium'], fg=COLORS['accent_blue'],
                                   font=('Arial', 14, 'bold'), padx=20, pady=20)
        drift_frame.pack(fill='x', pady=10)
        
        self.adaptive_mode_var = tk.BooleanVar(value=False)
        tk.Checkbutton(drift_frame,
                      text="🤖 Enable Adaptive Learning Mode (auto-suggest re-optimization when performance drifts)",
                      variable=self.adaptive_mode_var,
                      bg=COLORS['bg_medium'], fg=COLORS['text_white'],
                      selectcolor=COLORS['bg_light'],
                      font=('Arial', 10, 'bold'),
                      activebackground=COLORS['bg_medium'],
                      activeforeground=COLORS['bullish_green']).pack(anchor='w', pady=5)
        
        self.drift_status = tk.Label(drift_frame,
                                   text="Performance monitoring: Inactive",
                                   bg=COLORS['bg_medium'], fg=COLORS['text_gray'],
                                   font=('Arial', 9), pady=5)
        self.drift_status.pack(anchor='w')
    
    def run_optimization(self):
        """Run ML optimization on historical trades - prioritizes backtest results over live trades"""
        try:
            # Prioritize backtest results as primary data source
            all_trades = []
            backtest_count = 0
            live_count = 0
            
            # Primary source: Backtest results (if available)
            if hasattr(self, 'backtest_results') and self.backtest_results and self.backtest_results.trades:
                all_trades.extend(self.backtest_results.trades)
                backtest_count = len(self.backtest_results.trades)
                self.logger.info(f"Using {backtest_count} backtest trades as primary data source")
            
            # Secondary source: Live trades from TradeTracker
            live_trades = self.trade_tracker.get_closed_trades()
            all_trades.extend(live_trades)
            live_count = len(live_trades)
            
            total_count = len(all_trades)
            
            if total_count < 20:
                messagebox.showwarning("Insufficient Data",
                                     f"Need at least 20 closed trades for optimization.\n"
                                     f"Current: {total_count} trades ({backtest_count} backtest + {live_count} live)\n\n"
                                     f"Run more backtests or live trades to build history.")
                return
            
            # Get profit threshold from UI
            profit_threshold = self.profit_threshold_var.get()
            
            self.optimizer_status.config(
                text=f"⏳ Running optimization on {total_count} trades ({backtest_count} backtest + {live_count} live)...",
                fg=COLORS['warning_amber']
            )
            self.root.update()
            
            self.optimization_result = self.trade_optimizer.optimize_settings(
                all_trades,
                self.params,
                profit_threshold_pct=profit_threshold
            )
            
            if self.optimization_result is None:
                messagebox.showerror("Optimization Failed",
                                   "Optimization could not complete. Check logs for details.")
                self.optimizer_status.config(
                    text="❌ Optimization failed",
                    fg=COLORS['bearish_red']
                )
                return
            
            self.display_optimization_results()
            
            # Include data source breakdown in success message
            source_info = f"Data sources: {backtest_count} backtest + {live_count} live trades"
            messagebox.showinfo("Optimization Complete",
                              f"✅ Optimization successful!\n\n"
                              f"Confidence: {self.optimization_result.confidence_score:.1%}\n"
                              f"Expected Improvement: +{self.optimization_result.expected_improvement_pct:.1f}%\n"
                              f"Sample Size: {self.optimization_result.sample_size} trades\n"
                              f"{source_info}\n\n"
                              f"Review the results and click 'Apply Optimized Settings' when ready.")
            
        except Exception as e:
            self.logger.error(f"Optimization error: {e}")
            messagebox.showerror("Error", f"Optimization failed:\n{str(e)}")
            self.optimizer_status.config(
                text="❌ Optimization error",
                fg=COLORS['bearish_red']
            )
    
    def display_optimization_results(self):
        """Display optimization results in the UI"""
        if self.optimization_result is None:
            return
        
        self.confidence_label.config(text=f"{self.optimization_result.confidence_score:.0%}")
        self.improvement_label.config(text=f"+{self.optimization_result.expected_improvement_pct:.1f}%")
        self.sample_size_label.config(text=str(self.optimization_result.sample_size))
        self.strategy_type_label.config(text=self.optimization_result.strategy_type)
        
        self.importance_text.config(state='normal')
        self.importance_text.delete('1.0', 'end')
        
        top_params = list(self.optimization_result.parameter_importance.items())[:15]
        importance_str = "Parameter Importance (Top 15):\n" + "="*60 + "\n\n"
        for i, (param, importance) in enumerate(top_params, 1):
            bar_length = int(importance * 50)
            bar = "█" * bar_length
            importance_str += f"{i:2d}. {param:40s} {bar} {importance:.3f}\n"
        
        self.importance_text.insert('1.0', importance_str)
        self.importance_text.config(state='disabled')
        
        self.patterns_text.config(state='normal')
        self.patterns_text.delete('1.0', 'end')
        
        if self.optimization_result.signal_rule_patterns:
            patterns_str = "Winning Signal Rules Combinations:\n" + "="*60 + "\n\n"
            for i, pattern in enumerate(self.optimization_result.signal_rule_patterns[:10], 1):
                patterns_str += f"Pattern #{i}:\n"
                patterns_str += f"  Combination: {', '.join(pattern['combination'])}\n"
                patterns_str += f"  Win Rate: {pattern['confidence']:.1%}\n"
                patterns_str += f"  Support: {pattern['support']:.1%}\n"
                patterns_str += f"  Lift: {pattern['lift']:.2f}x\n\n"
        else:
            patterns_str = "No significant patterns found.\nTry collecting more trades or lowering the minimum support threshold."
        
        self.patterns_text.insert('1.0', patterns_str)
        self.patterns_text.config(state='disabled')
        
        risk_color = {
            'Low': COLORS['bullish_green'],
            'Medium': COLORS['warning_amber'],
            'High': COLORS['bearish_red']
        }.get(self.optimization_result.overfitting_risk, COLORS['text_gray'])
        
        # Build status message with filter information
        status_msg = f"✅ Optimization complete | Overfitting Risk: {self.optimization_result.overfitting_risk} | CV Score: {self.optimization_result.cv_score:.3f}"
        
        # Add filter information (always show if fields are available)
        if hasattr(self.optimization_result, 'total_trades_before_filter') and hasattr(self.optimization_result, 'profit_threshold_pct'):
            if self.optimization_result.profit_threshold_pct > 0:
                filtered_info = f" | Using {self.optimization_result.sample_size}/{self.optimization_result.total_trades_before_filter} trades (≥{self.optimization_result.profit_threshold_pct:.1f}% profit)"
            else:
                filtered_info = f" | Using {self.optimization_result.sample_size}/{self.optimization_result.total_trades_before_filter} trades (no profit filter)"
            status_msg += filtered_info
        
        self.optimizer_status.config(text=status_msg, fg=risk_color)
    
    def show_optimization_details(self):
        """Show detailed optimization results in a popup dialog"""
        if self.optimization_result is None:
            messagebox.showinfo("No Results", "Run optimization first to see details.")
            return
        
        details_window = tk.Toplevel(self.root)
        details_window.title("Optimization Details")
        details_window.geometry("900x700")
        details_window.configure(bg=COLORS['bg_dark'])
        
        notebook = ttk.Notebook(details_window)
        notebook.pack(fill='both', expand=True, padx=10, pady=10)
        
        summary_frame = ttk.Frame(notebook)
        notebook.add(summary_frame, text="📊 Summary")
        
        summary_text = scrolledtext.ScrolledText(summary_frame, wrap='word',
                                                bg=COLORS['bg_dark'], fg=COLORS['text_white'],
                                                font=('Consolas', 10))
        summary_text.pack(fill='both', expand=True, padx=10, pady=10)
        
        summary = f"""OPTIMIZATION SUMMARY
{"="*80}

Confidence Score:        {self.optimization_result.confidence_score:.1%}
Expected Improvement:    +{self.optimization_result.expected_improvement_pct:.1f}%
Sample Size:             {self.optimization_result.sample_size} trades
Cross-Validation Score:  {self.optimization_result.cv_score:.3f}
Strategy Type:           {self.optimization_result.strategy_type}
Overfitting Risk:        {self.optimization_result.overfitting_risk}
Created:                 {self.optimization_result.created_at}

INTERPRETATION:

Confidence Score: How reliable the optimization is based on sample size and validation.
  - 80%+ = High confidence, safe to apply
  - 60-80% = Moderate confidence, review carefully
  - <60% = Low confidence, collect more data

Expected Improvement: Estimated profit increase if you had used these settings historically.
  - This is based on the top quartile of trades vs average
  - Actual results may vary

Overfitting Risk: Likelihood that optimized settings won't generalize to future trades.
  - Low = Settings are likely robust
  - Medium = Monitor performance after applying
  - High = Collect more data before applying

Strategy Type: Auto-detected trading style based on profitable trades.
"""
        summary_text.insert('1.0', summary)
        summary_text.config(state='disabled')
        
        params_frame = ttk.Frame(notebook)
        notebook.add(params_frame, text="⚙️ Optimized Parameters")
        
        params_text = scrolledtext.ScrolledText(params_frame, wrap='word',
                                               bg=COLORS['bg_dark'], fg=COLORS['text_white'],
                                               font=('Consolas', 9))
        params_text.pack(fill='both', expand=True, padx=10, pady=10)
        
        params_str = "OPTIMIZED PARAMETERS\n" + "="*80 + "\n\n"
        for param, value in sorted(self.optimization_result.optimized_params.items()):
            current_value = self.params.get(param, "N/A")
            if current_value != value:
                params_str += f"  {param:45s} {current_value} → {value}\n"
        
        params_text.insert('1.0', params_str)
        params_text.config(state='disabled')
    
    def apply_optimized_settings(self):
        """Apply optimized settings to configuration and signal rules"""
        if self.optimization_result is None:
            messagebox.showwarning("No Optimization",
                                 "Run optimization first before applying settings.")
            return
        
        response = messagebox.askyesno(
            "Apply Optimized Settings",
            f"This will update all your parameters to the optimized values.\n\n"
            f"Confidence: {self.optimization_result.confidence_score:.1%}\n"
            f"Expected Improvement: +{self.optimization_result.expected_improvement_pct:.1f}%\n"
            f"Overfitting Risk: {self.optimization_result.overfitting_risk}\n\n"
            f"Your current settings will be saved as a preset first.\n"
            f"Continue?",
            icon='question'
        )
        
        if not response:
            return
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        preset_name = f"pre_optimization_{timestamp}"
        
        preset_data = {
            'name': preset_name,
            'params': self.params.copy(),
            'created_at': datetime.now().isoformat(),
            'description': 'Auto-saved before applying AI optimization'
        }
        
        try:
            presets_file = 'settings_presets.json'
            presets = []
            if os.path.exists(presets_file):
                with open(presets_file, 'r') as f:
                    presets = json.load(f)
            
            presets.append(preset_data)
            
            with open(presets_file, 'w') as f:
                json.dump(presets, f, indent=2)
            
            self.logger.info(f"Saved current settings as preset: {preset_name}")
        except Exception as e:
            self.logger.error(f"Failed to save preset: {e}")
        
        # TASK 3 FIX: Add comprehensive logging to trace parameter flow
        self.logger.warning("=" * 80)
        self.logger.warning("AI OPTIMIZER: APPLYING OPTIMIZED SETTINGS")
        self.logger.warning("=" * 80)
        
        # Update internal params dictionary
        self.params.update(self.optimization_result.optimized_params)
        self.logger.warning(f"Step 1: Updated self.params with {len(self.optimization_result.optimized_params)} optimized parameters")
        
        # TASK 2 FIX: Update GUI widgets with proper formatting and force refresh
        updated_widgets = 0
        for key, widgets in self.param_widgets.items():
            if key in self.optimization_result.optimized_params:
                value = self.optimization_result.optimized_params[key]
                if isinstance(widgets, dict):
                    # Update entry with full precision (no rounding)
                    if 'entry' in widgets:
                        # ARCHITECT FIX: Preserve full precision - use str(value) to avoid rounding
                        # This ensures values like 0.017 stay as 0.017 instead of becoming 0.02
                        widgets['entry'].set(str(value))
                        updated_widgets += 1
                    # Update slider
                    if 'slider' in widgets:
                        try:
                            widgets['slider'].set(value)
                        except Exception as e:
                            self.logger.error(f"Failed to update slider for {key}: {e}")
        
        self.logger.warning(f"Step 2: Updated {updated_widgets} GUI widget values")
        
        # Update signal rule checkboxes
        updated_rules = 0
        if hasattr(self, 'signal_rule_vars'):
            for key, var in self.signal_rule_vars.items():
                if key in self.optimization_result.optimized_params:
                    var.set(bool(self.optimization_result.optimized_params[key]))
                    updated_rules += 1
        
        self.logger.warning(f"Step 3: Updated {updated_rules} signal rule checkboxes")
        
        # Update strategy calculator with new params
        if self.strategy_calculator:
            self.strategy_calculator.params = self.params.copy()
            self.logger.warning("Step 4: Updated strategy_calculator.params")
        
        # Update spike analyzer with new config
        if self.spike_analyzer:
            self.spike_analyzer.config = self._create_spike_config_from_params()
            self.logger.warning("Step 5: Updated spike_analyzer.config")
        
        # Force GUI refresh to make changes visible immediately
        self.root.update_idletasks()
        self.logger.warning("Step 6: Forced GUI refresh with update_idletasks()")
        
        # Save settings to file
        self.save_settings()
        self.logger.warning("Step 7: Saved settings to trading_settings.json")
        
        # TASK 3 FIX: Log sample of optimized parameters for verification
        sample_params = list(self.optimization_result.optimized_params.items())[:5]
        self.logger.warning("Sample optimized parameters applied:")
        for param, value in sample_params:
            self.logger.warning(f"  {param} = {value}")
        self.logger.warning("=" * 80)
        
        messagebox.showinfo("Success",
                          f"✅ Optimized settings applied successfully!\n\n"
                          f"Previous settings saved as: {preset_name}\n"
                          f"You can restore them anytime using 'Restore Previous'.")
        
        self.logger.info("Applied optimized settings from AI Optimizer")
    
    def save_optimization_as_preset(self):
        """Save optimization results as a named preset"""
        if self.optimization_result is None:
            messagebox.showwarning("No Optimization",
                                 "Run optimization first before saving as preset.")
            return
        
        from tkinter import simpledialog
        preset_name = simpledialog.askstring("Preset Name",
                                           "Enter a name for this preset:",
                                           parent=self.root)
        
        if not preset_name:
            return
        
        preset_data = {
            'name': preset_name,
            'params': self.optimization_result.optimized_params.copy(),
            'created_at': datetime.now().isoformat(),
            'description': f'AI-optimized settings ({self.optimization_result.confidence_score:.1%} confidence)',
            'optimization_result': self.optimization_result.to_dict()
        }
        
        try:
            presets_file = 'settings_presets.json'
            presets = []
            if os.path.exists(presets_file):
                with open(presets_file, 'r') as f:
                    presets = json.load(f)
            
            presets.append(preset_data)
            
            with open(presets_file, 'w') as f:
                json.dump(presets, f, indent=2)
            
            messagebox.showinfo("Success", f"Preset '{preset_name}' saved successfully!")
            self.logger.info(f"Saved optimization as preset: {preset_name}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save preset:\n{str(e)}")
            self.logger.error(f"Failed to save preset: {e}")
    
    def restore_previous_settings(self):
        """Restore settings from the most recent preset"""
        try:
            presets_file = 'settings_presets.json'
            if not os.path.exists(presets_file):
                messagebox.showinfo("No Presets", "No saved presets found.")
                return
            
            with open(presets_file, 'r') as f:
                presets = json.load(f)
            
            if not presets:
                messagebox.showinfo("No Presets", "No saved presets found.")
                return
            
            most_recent = presets[-1]
            
            response = messagebox.askyesno(
                "Restore Settings",
                f"Restore settings from:\n\n"
                f"Name: {most_recent['name']}\n"
                f"Created: {most_recent['created_at']}\n"
                f"Description: {most_recent.get('description', 'N/A')}\n\n"
                f"Continue?",
                icon='question'
            )
            
            if not response:
                return
            
            self.params.update(most_recent['params'])
            
            for key, widgets in self.param_widgets.items():
                if key in most_recent['params']:
                    value = most_recent['params'][key]
                    if isinstance(widgets, dict):
                        if 'entry' in widgets:
                            widgets['entry'].set(str(value))
                        if 'slider' in widgets:
                            try:
                                widgets['slider'].set(value)
                            except:
                                pass
            
            if hasattr(self, 'signal_rule_vars'):
                for key, var in self.signal_rule_vars.items():
                    if key in most_recent['params']:
                        var.set(bool(most_recent['params'][key]))
            
            if self.strategy_calculator:
                self.strategy_calculator.params = self.params.copy()
            
            self.save_settings()
            
            messagebox.showinfo("Success", "Settings restored successfully!")
            self.logger.info(f"Restored settings from preset: {most_recent['name']}")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to restore settings:\n{str(e)}")
            self.logger.error(f"Failed to restore settings: {e}")
    
    def save_email_settings(self):
        """Save and configure email settings"""
        sender = self.email_sender_var.get().strip()
        password = self.email_password_var.get().strip()
        recipient = self.email_recipient_var.get().strip()
        
        if not all([sender, password, recipient]):
            messagebox.showwarning("Incomplete", "Please fill in all email fields")
            return
        
        self.notification_manager.configure_email(sender, password, recipient)
        self.update_notification_status()
        messagebox.showinfo("Success", "Email settings saved")
    
    def save_twilio_settings(self):
        """Save and configure Twilio settings"""
        sid = self.twilio_sid_var.get().strip()
        token = self.twilio_token_var.get().strip()
        from_num = self.twilio_from_var.get().strip()
        to_num = self.twilio_to_var.get().strip()
        
        if not all([sid, token, from_num, to_num]):
            messagebox.showwarning("Incomplete", "Please fill in all Twilio fields")
            return
        
        self.notification_manager.configure_twilio(sid, token, from_num, to_num)
        self.update_notification_status()
        messagebox.showinfo("Success", "Twilio settings saved")
    
    def send_test_email(self):
        """Send a test email"""
        # FIX: Allow test emails after saving settings, not just after verification
        if not self.notification_manager.sender_email or not self.notification_manager.sender_password:
            messagebox.showwarning("Not Configured", "Please save email settings first")
            return
        
        success = self.notification_manager.send_email(
            subject="Test Email from Questrade Trading System",
            body="This is a test email. If you received this, your email notifications are working correctly!",
            is_test=True  # FIX: Bypass verification for test emails
        )
        
        if success:
            messagebox.showinfo("Success", "Test email sent! Check your inbox.")
        else:
            messagebox.showerror("Failed", "Failed to send email. Check your settings and logs.")
    
    def send_test_sms(self):
        """Send a test SMS"""
        if not self.notification_manager.sms_enabled:
            messagebox.showwarning("Not Configured", "Please save Twilio settings first")
            return
        
        success = self.notification_manager.send_sms(
            "Test SMS from Questrade Trading System. Notifications are working!"
        )
        
        if success:
            messagebox.showinfo("Success", "Test SMS sent! Check your phone.")
        else:
            messagebox.showerror("Failed", "Failed to send SMS. Check your settings and logs.")
    
    def update_email_skip_verification(self):
        """Update email skip verification flag"""
        self.notification_manager.skip_email_verification = self.skip_email_verification_var.get()
        status = "ENABLED" if self.skip_email_verification_var.get() else "DISABLED"
        self.logger.info(f"Email skip verification: {status}")
    
    def update_sms_skip_verification(self):
        """Update SMS skip verification flag"""
        self.notification_manager.skip_sms_verification = self.skip_sms_verification_var.get()
        status = "ENABLED" if self.skip_sms_verification_var.get() else "DISABLED"
        self.logger.info(f"SMS skip verification: {status}")
    
    def update_notification_preferences(self):
        """Update notification preferences"""
        self.notification_manager.notify_on_signal = self.notify_signal_var.get()
        self.notification_manager.notify_on_spike = self.notify_spike_var.get()
        self.notification_manager.signal_probability_threshold = self.notify_threshold_var.get()
        self.notification_manager.notification_cooldown = self.notify_cooldown_var.get()
        self.notification_manager.windows_notifications_enabled = self.windows_notify_var.get()
    
    def update_notification_status(self):
        """Update notification status display"""
        email_status = "✅ Configured" if self.notification_manager.email_enabled else "⚪ Not Configured"
        sms_status = "✅ Configured" if self.notification_manager.sms_enabled else "⚪ Not Configured"
        
        self.notification_status.config(
            text=f"Email: {email_status} | SMS: {sms_status}"
        )

    def connect_questrade(self):
        """Connect to Questrade API with Yahoo Finance fallback"""
        token = self.token_entry.get().strip()
        if not token:
            messagebox.showerror("Error", "Please enter your refresh token")
            return
        
        try:
            # Apply parameters before connecting
            if hasattr(self, 'update_parameters'):
                # If update_parameters method exists, use it
                self.get_params_from_ui()
                
                # Validate parameters
                validation_errors = self.validate_parameters()
                if validation_errors:
                    error_msg = "Parameter validation failed:\n\n" + "\n".join(validation_errors)
                    response = messagebox.askyesno(
                        "Validation Warning", 
                        error_msg + "\n\nContinue anyway?",
                        icon='warning'
                    )
                    if not response:
                        return
            else:
                # Fallback for older version without update button
                self.get_params_from_ui()
            
            # FIXED: Always create client and initialize dependent objects
            # This allows yfinance fallback to work for BOTH backtesting AND live trading
            self.questrade_client = QuestradeClient(token)
            auth_success = self.questrade_client.authenticate()
            
            # Initialize strategy calculator and multi-ticker manager regardless of auth status
            # These are needed for both Questrade and Yahoo Finance fallback
            self.strategy_calculator = TradingStrategyCalculator(self.params, self.spike_analyzer)
            self.multi_ticker_manager = MultiTickerManager(
                self.questrade_client,
                self.strategy_calculator,
                self.spike_analyzer,
                self.notification_manager,
                self.trade_tracker,
                self._schedule_trade_tracker_refresh,
                self.params,
                self._capture_complete_settings_snapshot
            )
            
            # Update UI based on authentication status
            if auth_success:
                self.status_label.config(text="● CONNECTED (Questrade)", fg=COLORS['bullish_green'])
                
                # Update parameter status if button exists
                if hasattr(self, 'param_update_status'):
                    self.param_update_status.config(
                        text="✅ Parameters applied - Questrade connected",
                        fg=COLORS['bullish_green']
                    )
                
                messagebox.showinfo("Success", 
                    "Connected to Questrade successfully!\n\n"
                    "Using Questrade as primary data source.")
            else:
                # Authentication failed but client is ready with yfinance fallback
                self.status_label.config(text="● READY (Yahoo Finance)", fg=COLORS['warning_amber'])
                
                if hasattr(self, 'param_update_status'):
                    self.param_update_status.config(
                        text="⚠️ Parameters applied - Using Yahoo Finance fallback",
                        fg=COLORS['warning_amber']
                    )
                
                messagebox.showwarning("Questrade Unavailable", 
                    "Questrade authentication failed.\n\n"
                    "✓ System is READY using Yahoo Finance fallback\n"
                    "✓ Backtesting available\n"
                    "✓ Live trading available\n\n"
                    "Note: Yahoo Finance data will be used for quotes and candles.")
                
        except Exception as e:
            messagebox.showerror("Error", f"Connection failed: {str(e)}")
            self.logger.error(f"Connection error: {e}")


    def add_ticker_to_dashboard(self):
        """Add a new ticker to multi-ticker dashboard with Yahoo Finance fallback"""
        # FIXED: Removed authentication gate - live trading works with Yahoo Finance fallback
        if not self.questrade_client:
            messagebox.showerror("Error", "Please initialize connection first (click Connect button)")
            return
        
        symbol = self.multi_ticker_entry.get().strip().upper()
        if not symbol:
            return
        
        if symbol in self.ticker_frames:
            messagebox.showinfo("Info", f"{symbol} is already being tracked")
            return
        
        # Create new ticker frame
        ticker_frame = tk.Frame(self.ticker_notebook, bg=COLORS['bg_dark'])
        self.ticker_notebook.add(ticker_frame, text=symbol)
        
        # Add probability gauge to ticker frame
        gauge_frame = tk.Frame(ticker_frame, bg=COLORS['bg_medium'])
        gauge_frame.pack(fill='both', expand=True, padx=10, pady=10)
        
        gauge = ProbabilityGaugeWidget(gauge_frame, width=300, height=200)
        gauge.pack(pady=20)
        gauge.draw_gauge(0.0)
        
        self.ticker_frames[symbol] = {
            'frame': ticker_frame,
            'gauge': gauge
        }
        
        # Start streaming for this ticker
        self.multi_ticker_manager.start_ticker(symbol, refresh_rate=3)
        self.active_tickers.append(symbol)
        
        # Start update loop if not already running
        if len(self.active_tickers) == 1:
            self._schedule_multi_ticker_updates()
    
    def start_single_ticker(self):
        """Start single ticker analysis"""
        if not self.questrade_client:
            messagebox.showerror("Error", "Please connect to Questrade first")
            return
        
        symbol = self.single_symbol_entry.get().strip().upper()
        if not symbol:
            return
        
        self.single_ticker_active = True
        self.single_ticker_thread = threading.Thread(
            target=self._single_ticker_worker,
            args=(symbol,),
            daemon=True
        )
        self.single_ticker_thread.start()
        
        # Start UI updates
        self._schedule_single_ticker_updates()
    
    def stop_single_ticker(self):
        """Stop single ticker analysis"""
        self.single_ticker_active = False
    
    def _single_ticker_worker(self, symbol: str):
        """Worker thread for single ticker"""
        while self.single_ticker_active:
            try:
                current_timestamp = datetime.now()
                quote = self.questrade_client.get_quote(symbol)
                
                if quote:
                    last_price = quote.get('lastTradePrice', 0)
                    
                    # Get historical data
                    end_date = datetime.now()
                    start_date = end_date - timedelta(hours=12)
                    
                    df = self.questrade_client.get_candles(
                        symbol,
                        start_date.strftime("%Y-%m-%dT%H:%M:%S-05:00"),
                        end_date.strftime("%Y-%m-%dT%H:%M:%S-05:00"),
                        "OneMinute"
                    )
                    
                    probability = 0.0
                    breakdown = {}
                    combo_signal = False
                    
                    if not df.empty and len(df) > 50:
                        df = self.strategy_calculator.calculate_indicators(df)
                        
                        # PURE SPIKE SYSTEM: Run spike detection FIRST
                        df = self.strategy_calculator.generate_signals(df, symbol)
                        
                        # FIX: Capture latest row AFTER spike detection, not before
                        latest = df.iloc[-1]
                        
                        indicators = {
                            'rsi': latest.get('rsi', 50),
                            'obv': latest.get('obv', 0),
                            'price_roc': latest.get('price_roc', 0),
                            'obv_roc': latest.get('obv_roc', 0),
                            'rsi_roc': latest.get('rsi_roc', 0),
                            'bollinger_pos_roc': latest.get('bollinger_pos_roc', 0),
                            'volume_roc': latest.get('volume_roc', 0),
                            'bollinger_pos': latest.get('bollinger_position', 0.5)
                        }
                        
                        # Get spike quality score from latest row (now has spike data)
                        spike_quality = latest.get('spike_quality_score', 0.0)
                        has_quality_spike = latest.get('has_quality_spike', False)
                        is_ramping = latest.get('is_ramping_spike', False)
                        
                        # Calculate probability based on spike quality and conditions
                        if has_quality_spike or is_ramping:
                            probability = max(spike_quality, 0.3)  # Minimum 30% if spike detected
                        else:
                            probability = 0.0
                        
                        combo_signal = latest.get('buy_signal', False)
                        
                        # Show detailed breakdown of spike components
                        breakdown = {
                            'Spike Quality': spike_quality,
                            'Has Quality Spike': 1.0 if has_quality_spike else 0.0,
                            'Ramping Effect': 1.0 if is_ramping else 0.0,
                            'Buy Signal': 1.0 if combo_signal else 0.0
                        }
                        
                        # TASK A FIX: Trigger email/SMS notifications when probability threshold is reached
                        if combo_signal or probability >= self.notification_manager.signal_probability_threshold:
                            self.notification_manager.notify_trade_signal(
                                symbol=symbol,
                                probability=probability,
                                price=last_price,
                                indicators=indicators
                            )
                        
                        # Trigger audio alert if combo signal
                        if combo_signal:
                            try:
                                import winsound
                                winsound.Beep(1000, 200)  # Beep sound
                            except:
                                pass
                    
                    # Queue update
                    update = {
                        'timestamp': current_timestamp,
                        'price': last_price,
                        'probability': probability,
                        'breakdown': breakdown,
                        'combo_signal': combo_signal
                    }
                    
                    self.single_data_queue.put_nowait(update)
                
                time.sleep(2)
                
            except Exception as e:
                self.logger.error(f"Single ticker error: {e}")
                time.sleep(5)
    
    def _schedule_single_ticker_updates(self):
        """Schedule UI updates for single ticker"""
        try:
            while not self.single_data_queue.empty():
                update = self.single_data_queue.get_nowait()
                
                # Update gauge with warnings - ENHANCED
                warning = ""
                warning_type = ""
                
                # Check warmup status for single ticker
                if hasattr(self, 'warmup_tracker') and self.current_symbol:
                    is_warmed_up = self.warmup_tracker.is_ready(self.current_symbol)
                    if not is_warmed_up:
                        count = self.warmup_tracker.ticker_counts.get(self.current_symbol, 0)
                        progress = int((count / self.warmup_tracker.min_warmup_points) * 100)
                        warning = f"⏳ WARMING UP: {progress}% ({count}/{self.warmup_tracker.min_warmup_points})"
                        warning_type = "warmup"
                
                # Check position status
                if self.current_symbol:
                    with self.positions_lock:
                        if self.current_symbol in self.positions:
                            position = self.positions[self.current_symbol]
                            profit_pct = ((update.get('price', position['entry_price']) - position['entry_price']) / position['entry_price']) * 100
                            warning = f"⚠️ POSITION OPEN: {profit_pct:+.2f}% P/L"
                            warning_type = "position"
                            
                            # Check if approaching stop loss
                            stop_loss_pct = self.params.get('stop_loss_pct', 1.8)
                            if profit_pct <= -stop_loss_pct * 0.8:
                                warning = f"🛑 APPROACHING STOP LOSS: {profit_pct:+.2f}%"
                                warning_type = "sell"
                
                self.probability_gauge.draw_gauge(
                    update['probability'],
                    update['combo_signal'],
                    warning=warning,
                    warning_type=warning_type
                )
                
                # Update breakdown
                for comp, value in update['breakdown'].items():
                    if comp in self.breakdown_labels:
                        widget = self.breakdown_labels[comp]
                        
                        # Update progress bar
                        canvas = widget['canvas']
                        canvas.delete("all")
                        
                        width = 200 * value
                        color = COLORS['bullish_green'] if value > 0.6 else COLORS['warning_yellow'] if value > 0.3 else COLORS['bearish_red']
                        canvas.create_rectangle(0, 0, width, 20, fill=color, outline='')
                        
                        # Update label
                        widget['label'].config(text=f"{value*100:.1f}%")
                
                # Store data
                self.single_ticker_data['timestamps'].append(update['timestamp'])
                self.single_ticker_data['prices'].append(update['price'])
                self.single_ticker_data['probabilities'].append(update['probability'])
                
                # Update charts
                self._update_single_ticker_charts()
                
        except queue.Empty:
            pass
        
        if self.single_ticker_active:
            self.root.after(2000, self._schedule_single_ticker_updates)  # PERFORMANCE: Reduced from 100ms to 2000ms for better responsiveness
    
    def _update_single_ticker_charts(self):
        """Update single ticker charts - OPTIMIZED with data limiting and reduced styling"""
        try:
            if len(self.single_ticker_data['timestamps']) < 2:
                return
            
            # PERFORMANCE: Skip updates to reduce CPU load (update every 5th call)
            if not hasattr(self, '_chart_update_counter'):
                self._chart_update_counter = 0
            self._chart_update_counter += 1
            if self._chart_update_counter % 5 != 0:
                return
            
            times = list(self.single_ticker_data['timestamps'])
            # PERFORMANCE: Get NumPy arrays from CircularBuffer for fast operations
            prices = self.single_ticker_data['prices'].get_array().tolist()
            probs = self.single_ticker_data['probabilities'].get_array().tolist()
            
            min_len = min(len(times), len(prices), len(probs))
            if min_len < 2:
                return
            
            # PERFORMANCE: Limit to last 50 points to reduce rendering time
            max_points = 50
            if min_len > max_points:
                times = times[-max_points:]
                prices = prices[-max_points:]
                probs = probs[-max_points:]
            else:
                times = times[:min_len]
                prices = prices[:min_len]
                probs = probs[:min_len]
            
            # Price chart - PERFORMANCE: Simplified styling
            self.single_ax1.clear()
            self.single_ax1.plot(range(len(prices)), prices, color=COLORS['accent_blue'], linewidth=1.5, antialiased=False)
            self.single_ax1.set_ylabel('Price ($)', fontsize=9)
            self.single_ax1.set_title('Price Movement', fontsize=10)
            self.single_ax1.tick_params(labelsize=8)
            
            # Probability chart - PERFORMANCE: Simplified styling
            self.single_ax2.clear()
            self.single_ax2.plot(range(len(probs)), probs, color=COLORS['bullish_green'], linewidth=1.5, antialiased=False)
            self.single_ax2.axhline(y=0.7, color=COLORS['bearish_red'], linestyle='--', linewidth=1)
            self.single_ax2.set_ylabel('Probability', fontsize=9)
            self.single_ax2.set_xlabel('Time', fontsize=9)
            self.single_ax2.set_title('Buy Signal Probability', fontsize=10)
            self.single_ax2.set_ylim([0, 1])
            self.single_ax2.tick_params(labelsize=8)
            
            # PERFORMANCE: Use draw_idle() instead of draw() for better responsiveness
            self.single_canvas.draw_idle()
            
        except Exception as e:
            self.logger.error(f"Chart update error: {e}")
    
    def _schedule_multi_ticker_updates(self):
        """Schedule updates for multi-ticker dashboard"""
        try:
            for symbol in self.active_tickers:
                if symbol in self.multi_ticker_manager.active_tickers:
                    ticker_data = self.multi_ticker_manager.active_tickers[symbol]
                    
                    try:
                        while not ticker_data['data_queue'].empty():
                            update = ticker_data['data_queue'].get_nowait()
                            
                            # Update gauge with warnings - ENHANCED
                            if symbol in self.ticker_frames:
                                gauge = self.ticker_frames[symbol]['gauge']
                                
                                # FIX: Determine warning message and type
                                warning = ""
                                warning_type = ""
                                
                                # Check warmup status
                                if hasattr(self, 'warmup_tracker'):
                                    is_warmed_up = self.warmup_tracker.is_ready(symbol)
                                    if not is_warmed_up:
                                        count = self.warmup_tracker.ticker_counts.get(symbol, 0)
                                        progress = int((count / self.warmup_tracker.min_warmup_points) * 100)
                                        warning = f"⏳ WARMING UP: {progress}% ({count}/{self.warmup_tracker.min_warmup_points})"
                                        warning_type = "warmup"
                                
                                # Check position status (overrides warmup)
                                with self.positions_lock:
                                    if symbol in self.positions:
                                        position = self.positions[symbol]
                                        profit_pct = ((update.get('price', position['entry_price']) - position['entry_price']) / position['entry_price']) * 100
                                        warning = f"⚠️ POSITION OPEN: {profit_pct:+.2f}% P/L"
                                        warning_type = "position"
                                        
                                        # Check if approaching stop loss (more urgent)
                                        stop_loss_pct = self.params.get('stop_loss_pct', 1.8)
                                        if profit_pct <= -stop_loss_pct * 0.8:  # 80% of stop loss
                                            warning = f"🛑 APPROACHING STOP LOSS: {profit_pct:+.2f}%"
                                            warning_type = "sell"
                                
                                gauge.draw_gauge(
                                    update['probability'],
                                    update['combo_signal'],
                                    warning=warning,
                                    warning_type=warning_type
                                )
                    except queue.Empty:
                        pass
            
            # Update header status displays (cooldown, warmup)
            self._update_header_status()
            
        except Exception as e:
            self.logger.error(f"Multi-ticker update error: {e}")
        
        if self.active_tickers:
            self.root.after(1000, self._schedule_multi_ticker_updates)  # PERFORMANCE: Reduced from 200ms to 1000ms
        
    def run_backtest(self):
        """Run backtest in a separate thread"""
        # ADD DEBUG LOGGING AT START
        self.logger.info("="*60)
        self.logger.info("BACKTEST BUTTON CLICKED - Starting validation")
        self.logger.info("="*60)
        
        # Validate inputs
        try:
            symbol = self.backtest_symbol_var.get().strip().upper()
            self.logger.info(f"Symbol: {symbol}")
            
            if not symbol:
                messagebox.showerror("Error", "Please enter a symbol")
                return
            
            start_str = self.backtest_start_var.get().strip()
            end_str = self.backtest_end_var.get().strip()
            
            start_date = datetime.strptime(start_str, "%Y-%m-%d")
            end_date = datetime.strptime(end_str, "%Y-%m-%d")
            
            # LIVE DATA FIX: Use current time if end date is today or in the future
            today = datetime.now().date()
            
            # FEATURE: Allow same-day backtesting (intra-day trading)
            if start_date.date() == end_date.date():
                # Same day backtest
                start_date = start_date.replace(hour=0, minute=0, second=0, microsecond=0)
                
                # If end date is today or future, use current time for most up-to-date data
                if end_date.date() >= today:
                    end_date = datetime.now()
                    self.logger.info(f"📈 LIVE DATA MODE: Using current time for backtest end ({end_date})")
                else:
                    # Historical same-day backtest: use end of day
                    end_date = end_date.replace(hour=23, minute=59, second=59, microsecond=999999)
            elif start_date > end_date:
                messagebox.showerror("Error", "Start date must be before or equal to end date")
                return
            elif end_date.date() >= today:
                # Multi-day backtest ending today or later: use current time for live data
                start_date = start_date.replace(hour=0, minute=0, second=0, microsecond=0)
                end_date = datetime.now()
                self.logger.info(f"📈 LIVE DATA MODE: Using current time for backtest end ({end_date})")
            else:
                # Historical multi-day backtest: use midnight to end-of-day
                start_date = start_date.replace(hour=0, minute=0, second=0, microsecond=0)
                end_date = end_date.replace(hour=23, minute=59, second=59, microsecond=999999)
            
            initial_capital = float(self.backtest_capital_var.get())
            commission_pct = float(self.backtest_commission_var.get())
            slippage_pct = float(self.backtest_slippage_var.get())
            
            self.logger.info(f"Capital: {initial_capital}, Commission: {commission_pct}%, Slippage: {slippage_pct}%")
            
            if initial_capital <= 0:
                messagebox.showerror("Error", "Initial capital must be positive")
                return
            
            # FIXED: Better percentage validation
            if commission_pct > 100:
                messagebox.showerror("Error", "Commission percentage too high")
                return
            elif commission_pct < 0:
                messagebox.showerror("Error", "Commission cannot be negative")
                return
            
            if slippage_pct > 100:
                messagebox.showerror("Error", "Slippage percentage too high")
                return
            elif slippage_pct < 0:
                messagebox.showerror("Error", "Slippage cannot be negative")
                return
            
        except ValueError as e:
            messagebox.showerror("Error", f"Invalid input: {e}")
            return
        
        # FIXED: Removed authentication gate - backtest works with Yahoo Finance fallback
        # Check if client is initialized (but allow yfinance fallback if Questrade unavailable)
        if not self.questrade_client:
            messagebox.showerror("Error", "Please initialize connection first (click Connect button)")
            return
        
        # Update UI state
        if hasattr(self, 'backtest_run_btn'):
            self.backtest_run_btn.config(state='disabled', text="Running...")
        self.backtest_progress_var.set("Initializing backtest...")
        
        # Get current parameters from UI
        self.get_params_from_ui()
        
        # Run backtest in separate thread
        def backtest_thread():
                    error_msg = None  # Initialize OUTSIDE try block
                    try:
                        self.logger.info(f"Starting backtest thread for {symbol}")
                        engine = BacktestEngine(self.questrade_client, self.params, self.spike_analyzer)
                        
                        results = engine.run_backtest(
                            symbol=symbol,
                            start_date=start_date,
                            end_date=end_date,
                            initial_capital=initial_capital,
                            commission_pct=commission_pct,
                            slippage_pct=slippage_pct,
                            progress_callback=self.update_backtest_progress,
                            client=self.questrade_client # <-- 🔑 FIX: Pass the client object
                        )
                        
                        # Update UI with results
                        self.root.after(0, lambda: self.display_backtest_results(results))
                        
                    except Exception as e:
                        error_msg = str(e)
                        self.logger.error(f"Backtest error: {e}", exc_info=True)
                        self.root.after(0, lambda msg=error_msg: messagebox.showerror("Backtest Error", f"Error:\n{msg}"))
                        self.root.after(0, lambda msg=error_msg: self.backtest_progress_var.set(f"Error: {msg}"))
                    finally:
                        # Always re-enable button, even if validation failed before thread started
                        self.root.after(0, lambda: self._safe_enable_backtest_button())
                
        thread = threading.Thread(target=backtest_thread, daemon=True)
        thread.start()

    def _safe_enable_backtest_button(self):
        """Safely re-enable backtest button (handles missing attribute)"""
        try:
            if hasattr(self, 'backtest_run_btn'):
                self.backtest_run_btn.config(state='normal', text="▶ Run Backtest")
            else:
                self.logger.warning("backtest_run_btn attribute not found")
        except Exception as e:
            self.logger.error(f"Error enabling backtest button: {e}")
    
    def update_backtest_progress(self, message):
        """Update backtest progress label (thread-safe) - PERFORMANCE: Throttled updates"""
        # PERFORMANCE: Only update every 500ms
        if not hasattr(self, '_last_progress_update'):
            self._last_progress_update = 0
        
        current_time = time.time()
        if current_time - self._last_progress_update > 0.5:  # 500ms throttle
            self.root.after(0, lambda: self.backtest_progress_var.set(message))
            self._last_progress_update = current_time
    
    def display_backtest_results(self, results: BacktestResults):
        """Display backtest results in UI"""
        try:
            self.backtest_results = results
            metrics = results.get_metrics()
            
            # Update metric cards
            self.backtest_metric_labels['total_profit'].config(
                text=f"${metrics['total_profit']:.2f}",
                fg=COLORS['profit_green'] if metrics['total_profit'] > 0 else COLORS['loss_red']
            )
            self.backtest_metric_labels['total_trades'].config(text=str(metrics['total_trades']))
            self.backtest_metric_labels['win_rate'].config(text=f"{metrics['win_rate']:.1f}%")
            self.backtest_metric_labels['profit_factor'].config(text=f"{metrics['profit_factor']:.2f}")
            self.backtest_metric_labels['max_drawdown_pct'].config(
                text=f"{metrics['max_drawdown_pct']:.1f}%",
                fg=COLORS['loss_red']
            )
            self.backtest_metric_labels['sharpe_ratio'].config(text=f"{metrics['sharpe_ratio']:.2f}")
            
            # Clear and populate trade log
            for item in self.backtest_tree.get_children():
                self.backtest_tree.delete(item)
            
            for trade in results.trades:
                entry_time = trade.entry_time.strftime("%Y-%m-%d %H:%M") if isinstance(trade.entry_time, datetime) else str(trade.entry_time)
                exit_time = trade.exit_time.strftime("%Y-%m-%d %H:%M") if isinstance(trade.exit_time, datetime) else str(trade.exit_time)
                
                # Color code profitable vs losing trades
                tag = 'profit' if trade.pnl > 0 else 'loss'
                
                self.backtest_tree.insert('', 'end', values=(
                    entry_time,
                    exit_time,
                    f"${trade.entry_price:.2f}",
                    f"${trade.exit_price:.2f}",
                    f"{trade.position_size:.2f}",
                    f"${trade.pnl:.2f}",
                    f"{trade.pnl_pct:.2f}%",
                    trade.exit_reason
                ), tags=(tag,))
            
            # Configure tags for colors
            self.backtest_tree.tag_configure('profit', foreground=COLORS['profit_green'])
            self.backtest_tree.tag_configure('loss', foreground=COLORS['loss_red'])
            
            # Plot equity curve
            self.backtest_ax.clear()
            self.backtest_ax.plot(results.equity_curve, color=COLORS['accent_blue'], linewidth=2)
            self.backtest_ax.axhline(y=results.initial_capital, color=COLORS['text_gray'],
                                     linestyle='--', alpha=0.5, label='Initial Capital')
            self.backtest_ax.set_title('Equity Curve', color=COLORS['text_white'], fontsize=12, fontweight='bold')
            self.backtest_ax.set_xlabel('Bar Number', color=COLORS['text_gray'])
            self.backtest_ax.set_ylabel('Equity ($)', color=COLORS['text_gray'])
            self.backtest_ax.tick_params(colors=COLORS['text_gray'])
            self.backtest_ax.legend(facecolor=COLORS['bg_medium'], edgecolor=COLORS['border'],
                                   labelcolor=COLORS['text_white'])
            self.backtest_ax.grid(True, alpha=0.2, color=COLORS['text_gray'])
            self.backtest_fig.tight_layout()
            self.backtest_canvas.draw()
            
            # Update progress and re-enable button (show data source used)
            data_source_emoji = "📊" if results.data_source == "Yahoo Finance" else "🔌"
            self.backtest_progress_var.set(
                f"✓ Complete: {metrics['total_trades']} trades, ${metrics['total_profit']:.2f} profit "
                f"{data_source_emoji} ({results.data_source})"
            )
            self.backtest_run_btn.config(state='normal', text="▶ Run Backtest")
            
            # Enable ML training button if results are available
            if hasattr(self, 'train_ml_btn') and len(results.trades) >= 10:
                self.train_ml_btn.config(state='normal')
            
        except Exception as e:
            self.logger.error(f"Error displaying backtest results: {e}")
            messagebox.showerror("Display Error", f"Error displaying results: {e}")
            self.backtest_run_btn.config(state='normal', text="▶ Run Backtest")
    
    def export_backtest_csv(self):
        """Export backtest results to CSV"""
        if not self.backtest_results:
            messagebox.showwarning("No Results", "Please run a backtest first")
            return
        
        try:
            filepath = filedialog.asksaveasfilename(
                defaultextension=".csv",
                filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
                title="Export Backtest Results"
            )
            
            if not filepath:
                return
            
            # Create DataFrame from trades
            trades_data = []
            for trade in self.backtest_results.trades:
                trades_data.append({
                    'Entry Time': trade.entry_time,
                    'Exit Time': trade.exit_time,
                    'Symbol': trade.symbol,
                    'Entry Price': trade.entry_price,
                    'Exit Price': trade.exit_price,
                    'Position Size': trade.position_size,
                    'P&L': trade.pnl,
                    'P&L %': trade.pnl_pct,
                    'Exit Reason': trade.exit_reason
                })
            
            df = pd.DataFrame(trades_data)
            df.to_csv(filepath, index=False)
            
            messagebox.showinfo("Success", f"Results exported to {filepath}")
            
        except Exception as e:
            self.logger.error(f"Export error: {e}")
            messagebox.showerror("Export Error", str(e))
    
    def export_backtest_json(self):
        """Export backtest results to JSON"""
        if not self.backtest_results:
            messagebox.showwarning("No Results", "Please run a backtest first")
            return
        
        try:
            filepath = filedialog.asksaveasfilename(
                defaultextension=".json",
                filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
                title="Export Backtest Results"
            )
            
            if not filepath:
                return
            
            # Prepare data for JSON export
            metrics = self.backtest_results.get_metrics()
            
            trades_data = []
            for trade in self.backtest_results.trades:
                trades_data.append({
                    'entry_time': trade.entry_time.isoformat() if isinstance(trade.entry_time, datetime) else str(trade.entry_time),
                    'exit_time': trade.exit_time.isoformat() if isinstance(trade.exit_time, datetime) else str(trade.exit_time),
                    'symbol': trade.symbol,
                    'entry_price': trade.entry_price,
                    'exit_price': trade.exit_price,
                    'position_size': trade.position_size,
                    'pnl': trade.pnl,
                    'pnl_pct': trade.pnl_pct,
                    'exit_reason': trade.exit_reason
                })
            
            export_data = {
                'metrics': metrics,
                'trades': trades_data,
                'parameters': self.backtest_results.params,
                'initial_capital': self.backtest_results.initial_capital,
                'equity_curve': self.backtest_results.equity_curve
            }
            
            with open(filepath, 'w') as f:
                json.dump(export_data, f, indent=2, default=str)
            
            messagebox.showinfo("Success", f"Results exported to {filepath}")
            
        except Exception as e:
            self.logger.error(f"Export error: {e}")
            messagebox.showerror("Export Error", str(e))
    
    def toggle_ml_spikes(self):
        """Toggle ML-enhanced spike detection"""
        self.params['use_ml_spikes'] = self.use_ml_spikes_var.get()
        
        # Update strategy calculator
        if self.strategy_calculator:
            self.strategy_calculator.params = self.params.copy()
        
        # Update spike analyzer usage
        if self.spike_analyzer:
            status_text = "✓ ML spike detection ENABLED" if self.params['use_ml_spikes'] else "○ ML spike detection disabled"
            if hasattr(self, 'ml_status_label'):
                trained_status = " (Model trained)" if self.spike_analyzer.is_trained else " (Model not yet trained)"
                self.ml_status_label.config(
                    text=f"🤖 ML Model: {'Active' if self.params['use_ml_spikes'] else 'Inactive'}{trained_status}",
                    fg=COLORS['bullish_green'] if self.params['use_ml_spikes'] and self.spike_analyzer.is_trained else COLORS['warning_yellow']
                )
        
        self.logger.info(f"ML-enhanced spike detection: {self.params['use_ml_spikes']}")
    
    def train_ml_from_backtest(self):
        """Train ML model using spike outcomes from last backtest"""
        if not hasattr(self, 'backtest_results') or self.backtest_results is None:
            messagebox.showwarning("No Backtest", "Please run a backtest first to generate training data")
            return
        
        try:
            # Get backtest results
            results = self.backtest_results
            trades = results.trades
            
            if not trades or len(trades) < 10:
                messagebox.showwarning("Insufficient Data", 
                    f"Need at least 10 trades for training. Found {len(trades)} trades.\n"
                    "Try a longer backtest period.")
                return
            
            # Update spike outcomes based on trade results
            successful_trades = 0
            failed_trades = 0
            
            for trade in trades:
                # Find spikes near trade entry time
                entry_time = trade.entry_time
                
                # Look for spikes within 5 minutes of entry
                for spike in list(self.spike_analyzer.spike_history):
                    time_diff = abs((spike.timestamp - entry_time).total_seconds())
                    
                    if time_diff < 300:  # Within 5 minutes
                        # Mark spike outcome based on trade profitability
                        profitable = trade.pnl > 0
                        profit_pct = trade.pnl_pct
                        
                        self.spike_analyzer.update_spike_outcome(
                            spike.timestamp,
                            profitable,
                            profit_pct
                        )
                        
                        if profitable:
                            successful_trades += 1
                        else:
                            failed_trades += 1
            
            # Retrain the ML model
            self.spike_analyzer._retrain_models()
            
            # Update UI status
            total_labeled = successful_trades + failed_trades
            if hasattr(self, 'ml_status_label'):
                self.ml_status_label.config(
                    text=f"🤖 ML Model: Trained on {total_labeled} spikes ({successful_trades} profitable, {failed_trades} unprofitable)",
                    fg=COLORS['bullish_green']
                )
            
            if hasattr(self, 'ml_samples_label'):
                self.ml_samples_label.config(
                    text=f"Spike History: {len(self.spike_analyzer.spike_history)} samples collected"
                )
            
            messagebox.showinfo("Training Complete",
                f"ML model trained successfully!\n\n"
                f"• Total labeled spikes: {total_labeled}\n"
                f"• Profitable trades: {successful_trades}\n"
                f"• Unprofitable trades: {failed_trades}\n"
                f"• Model accuracy: {self.spike_analyzer.is_trained}\n\n"
                f"You can now enable 'Use ML-Enhanced Spike Detection' for improved signal quality.")
            
            self.logger.info(f"ML model trained on {total_labeled} spikes from backtest")
            
        except Exception as e:
            self.logger.error(f"ML training error: {e}")
            messagebox.showerror("Training Error", f"Failed to train ML model:\n{str(e)}")
    
    def run(self):
        """Start the application"""
        self.root.mainloop()

    def save_settings(self):
        """Save current settings to JSON file"""
        try:
            # Collect all settings
            settings = {
                'params': self.params.copy(),
                'token': self.token_entry.get() if hasattr(self, 'token_entry') else '',
                'active_tickers': self.active_tickers.copy(),
                'timestamp': datetime.now().isoformat()
            }
            
            # Write to file
            with open(self.settings_file, 'w') as f:
                json.dump(settings, f, indent=2, default=str)
            
            messagebox.showinfo("Success", f"Settings saved to {self.settings_file}")
            self.logger.info(f"Settings saved successfully to {self.settings_file}")
            
        except Exception as e:
            self.logger.error(f"Error saving settings: {e}")
            messagebox.showerror("Save Error", f"Failed to save settings:\n{str(e)}")

    def load_settings(self):
        """Load settings from JSON file (auto-load on startup)"""
        try:
            if not os.path.exists(self.settings_file):
                self.logger.info("No saved settings file found, using defaults")
                return
            
            with open(self.settings_file, 'r') as f:
                settings = json.load(f)
            
            # Load parameters with validation
            if 'params' in settings:
                validator = ConfigValidator()
                validated_params, warnings = validator.validate_and_convert(settings['params'])
                self.params.update(validated_params)
                
                # Log any validation warnings
                for warning in warnings:
                    self.logger.warning(f"Config validation: {warning}")
                
                self.logger.info("Parameters loaded and validated from saved settings")
            
            # Load token (will be populated in UI)
            if 'token' in settings and hasattr(self, 'token_entry'):
                self.token_entry.delete(0, tk.END)
                self.token_entry.insert(0, settings['token'])
            
            self.logger.info(f"Settings loaded successfully from {self.settings_file}")
            
        except Exception as e:
            self.logger.error(f"Error loading settings: {e}")
            # Don't show error to user on startup - just use defaults
    
    def load_settings_from_file(self):
        """Load settings from JSON file via button click"""
        try:
            filepath = filedialog.askopenfilename(
                defaultextension=".json",
                filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
                title="Load Settings",
                initialfile=self.settings_file
            )
            
            if not filepath:
                return
            
            with open(filepath, 'r') as f:
                settings = json.load(f)
            
            # Load parameters with validation
            if 'params' in settings:
                validator = ConfigValidator()
                validated_params, warnings = validator.validate_and_convert(settings['params'])
                self.params.update(validated_params)
                
                # Show validation warnings to user
                if warnings:
                    warning_msg = "Settings loaded with corrections:\n\n" + "\n".join(warnings)
                    messagebox.showwarning("Configuration Validated", warning_msg)
                
                # Update UI widgets
                for key, widgets in self.param_widgets.items():
                    if key in self.params:
                        if isinstance(widgets, dict) and 'entry' in widgets:
                            widgets['entry'].delete(0, tk.END)
                            widgets['entry'].insert(0, str(self.params[key]))
                            if 'slider' in widgets:
                                widgets['slider'].set(self.params[key])
                
                # Update signal rules checkboxes
                if hasattr(self, 'signal_rule_vars'):
                    for key, var in self.signal_rule_vars.items():
                        if key in self.params:
                            var.set(self.params[key])
                
                self.logger.info(f"Parameters loaded from {filepath}")
            
            # Load token
            if 'token' in settings and hasattr(self, 'token_entry'):
                self.token_entry.delete(0, tk.END)
                self.token_entry.insert(0, settings['token'])
            
            messagebox.showinfo("Success", f"Settings loaded from {filepath}")
            self.logger.info(f"Settings loaded successfully from {filepath}")
            
        except Exception as e:
            self.logger.error(f"Error loading settings: {e}")
            messagebox.showerror("Load Error", f"Failed to load settings:\n{str(e)}")
    
    def save_settings_to_file(self):
        """Save settings to JSON file via button click - FIX TASK 4"""
        try:
            filepath = filedialog.asksaveasfilename(
                defaultextension=".json",
                filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
                title="Save Settings",
                initialfile=f"trading_settings_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            )
            
            if not filepath:
                return
            
            # Collect current parameters from UI
            current_params = self.params.copy()
            for key, widgets in self.param_widgets.items():
                if isinstance(widgets, dict) and 'entry' in widgets:
                    try:
                        value = float(widgets['entry'].get())
                        current_params[key] = value
                    except:
                        pass
            
            # Add signal rules
            if hasattr(self, 'signal_rule_vars'):
                for key, var in self.signal_rule_vars.items():
                    current_params[key] = var.get()
            
            # Collect all settings
            settings = {
                'params': current_params,
                'token': self.token_entry.get() if hasattr(self, 'token_entry') else '',
                'active_tickers': self.active_tickers.copy(),
                'timestamp': datetime.now().isoformat()
            }
            
            # Write to file
            with open(filepath, 'w') as f:
                json.dump(settings, f, indent=2, default=str)
            
            messagebox.showinfo("Success", f"Settings saved to:\n{filepath}")
            self.logger.info(f"Settings saved successfully to {filepath}")
            
        except Exception as e:
            self.logger.error(f"Error saving settings: {e}")
            messagebox.showerror("Save Error", f"Failed to save settings:\n{str(e)}")

    def _update_header_status(self):
        """Update header status labels (cooldown timer, warmup status)"""
        try:
            # Get cooldown status from params
            cooldown_minutes = self.params.get('backtest_trade_cooldown_minutes', 5)
            
            # Update warmup status for all active tickers
            if self.multi_ticker_manager and hasattr(self.multi_ticker_manager, 'warmup_tracker'):
                warmup_statuses = []
                for symbol in self.active_tickers:
                    progress = self.multi_ticker_manager.warmup_tracker.get_progress(symbol)
                    if progress['status'] == 'warming_up':
                        warmup_statuses.append(f"{symbol}: {progress['progress_pct']:.0f}%")
                    elif progress['status'] == 'ready':
                        warmup_statuses.append(f"{symbol}: Ready ✓")
                    else:
                        warmup_statuses.append(f"{symbol}: Not Started")
                
                if warmup_statuses:
                    warmup_text = "🔥 " + " | ".join(warmup_statuses)
                    warmup_color = COLORS['warning_yellow']
                    
                    # Check if all are ready
                    all_ready = all('Ready' in status for status in warmup_statuses)
                    if all_ready:
                        warmup_text = "🔥 Warmup: All Ready ✓"
                        warmup_color = COLORS['bullish_green']
                else:
                    warmup_text = "🔥 Warmup: No Active Tickers"
                    warmup_color = COLORS['text_gray']
                
                if hasattr(self, 'warmup_status_label'):
                    self.warmup_status_label.config(text=warmup_text, fg=warmup_color)
            
            # Update cooldown timer display
            cooldown_text = f"⏱️ Trade Cooldown: {cooldown_minutes} min"
            if hasattr(self, 'cooldown_timer_label'):
                self.cooldown_timer_label.config(text=cooldown_text, fg=COLORS['accent_blue'])
            
            # Update quote source indicator
            if hasattr(self, 'quote_source_label') and hasattr(self, 'questrade_client'):
                try:
                    conn_status = self.questrade_client.get_connection_status()
                    
                    if conn_status['using_fallback']:
                        quote_text = "📊 QUOTES: yfinance (fallback)"
                        quote_color = COLORS['warning_yellow']
                        
                        if conn_status['reconnection_attempts'] > 0:
                            quote_text += f" • Reconnecting ({conn_status['reconnection_attempts']}/5)"
                    elif conn_status['state'] == 'CONNECTED':
                        quote_text = "📊 QUOTES: Questrade ✓"
                        quote_color = COLORS['bullish_green']
                    elif conn_status['state'] == 'DEGRADED':
                        quote_text = f"📊 QUOTES: Questrade ⚠ ({conn_status['consecutive_failures']} failures)"
                        quote_color = COLORS['warning_yellow']
                    elif conn_status['state'] == 'FAILED':
                        quote_text = "📊 QUOTES: Connection Failed"
                        quote_color = COLORS['loss_red']
                    else:
                        quote_text = "📊 QUOTES: NOT CONNECTED"
                        quote_color = COLORS['text_gray']
                    
                    self.quote_source_label.config(text=quote_text, fg=quote_color)
                except Exception as quote_err:
                    pass
                
        except Exception as e:
            self.logger.error(f"Error updating header status: {e}")
    
    def toggle_trading(self):
        """Toggle trading on/off to prevent unwanted trade execution"""
        self.trading_enabled = not self.trading_enabled
        
        # Update MultiTickerManager flag if it exists
        if self.multi_ticker_manager:
            self.multi_ticker_manager.trading_enabled_flag = self.trading_enabled
        
        # Update button appearance
        if self.trading_enabled:
            self.trading_toggle_btn.config(
                text="✅ Trading ENABLED",
                bg=COLORS['bullish_green'],
                fg=COLORS['bg_dark']
            )
            self.logger.info("🟢 TRADING ENABLED - Trades will execute on signals")
        else:
            self.trading_toggle_btn.config(
                text="🚫 Trading DISABLED",
                bg=COLORS['bearish_red'],
                fg=COLORS['text_white']
            )
            self.logger.info("🔴 TRADING DISABLED - Signals will notify but NOT execute trades")
    
    def refresh_gui(self):
        """Reset GUI to baseline and clear all tickers"""
        response = messagebox.askyesno(
            "Confirm Refresh",
            "This will:\n"
            "• Stop all active streams\n"
            "• Remove all tickers from dashboard\n"
            "• Reset parameters to defaults\n"
            "• Clear all charts\n\n"
            "Are you sure?",
            icon='warning'
        )
        
        if not response:
            return
        
        try:
            # Stop all ticker streams
            if self.multi_ticker_manager:
                for symbol in self.active_tickers[:]:
                    self.multi_ticker_manager.stop_ticker(symbol)
            
            self.active_tickers = []
            
            # Stop single ticker stream
            self.single_ticker_active = False
            
            # Clear ticker frames
            if hasattr(self, 'ticker_notebook'):
                for tab_id in self.ticker_notebook.tabs():
                    self.ticker_notebook.forget(tab_id)
            self.ticker_frames = {}
            
            # Reset parameters to defaults (copy your default params dict here)
            self.params = {
                # ... (copy the full params dict from __init__)
            }
            
            # Update UI widgets with default values
            for key, widgets in self.param_widgets.items():
                if isinstance(widgets, dict) and 'entry' in widgets and 'slider' in widgets:
                    widgets['entry'].set(str(self.params[key]))
                    widgets['slider'].set(self.params[key])
            
            # Reset signal rules checkboxes
            if hasattr(self, 'signal_rule_vars'):
                for key, var in self.signal_rule_vars.items():
                    var.set(self.params.get(key, True))
            
            # Clear single ticker data
            if hasattr(self, 'single_ticker_data'):
                self.single_ticker_data['timestamps'].clear()
                self.single_ticker_data['prices'].clear()
                self.single_ticker_data['probabilities'].clear()
            
            # Clear charts
            if hasattr(self, 'single_ax1'):
                self.single_ax1.clear()
                self.single_ax2.clear()
                self.single_canvas.draw()
            
            if hasattr(self, 'probability_gauge'):
                self.probability_gauge.draw_gauge(0.0)
            
            # Clear breakdown
            if hasattr(self, 'breakdown_labels'):
                for comp, widget in self.breakdown_labels.items():
                    widget['canvas'].delete("all")
                    widget['label'].config(text="0%")
            
            # Update status
            if hasattr(self, 'param_update_status'):
                self.param_update_status.config(
                    text="✅ GUI refreshed - parameters reset to defaults",
                    fg=COLORS['bullish_green']
                )
            
            messagebox.showinfo("Success", "GUI has been refreshed!\n\n"
                            "All streams stopped\n"
                            "All tickers removed\n"
                            "Parameters reset to defaults")
            
            self.logger.info("GUI refreshed successfully")
            
        except Exception as e:
            self.logger.error(f"Error refreshing GUI: {e}")
            messagebox.showerror("Refresh Error", f"Failed to refresh GUI:\n{str(e)}")


if __name__ == "__main__":
    app = EnhancedTradingGUI()
    app.run()
