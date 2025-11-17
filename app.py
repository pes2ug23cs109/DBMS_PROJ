from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
import mysql.connector
from mysql.connector import Error
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'your_secret_key_here_change_in_production'

# Database configuration
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': 'sql123',
    'database': 'DBMS_proj'
}

def get_db_connection():
    """Create and return a database connection"""
    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        return connection
    except Error as e:
        print(f"Error connecting to MySQL: {e}")
        return None

# ==================== AUTHENTICATION ====================

@app.route('/')
def index():
    """Home page"""
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Login page for users and admin"""
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        role = request.form.get('role', 'Customer')
        
        conn = get_db_connection()
        if conn:
            cursor = conn.cursor(dictionary=True)
            
            # Find user by email and verify password
            cursor.execute("""
                SELECT u.UserID, u.Role, u.Name, ue.Password
                FROM User u
                JOIN UserEmail ue ON u.UserID = ue.UserID
                WHERE ue.Email = %s AND u.Role = %s
            """, (email, role))
            
            user = cursor.fetchone()
            cursor.close()
            conn.close()
            
            if user:
                # Check if password matches (plain text comparison)
                if user['Password'] == password:
                    session['user_id'] = user['UserID']
                    session['role'] = user['Role']
                    session['name'] = user['Name']
                    
                    if user['Role'] == 'Admin':
                        return redirect(url_for('admin_dashboard'))
                    else:
                        return redirect(url_for('user_dashboard'))
                else:
                    flash('Invalid password', 'error')
            else:
                flash('Invalid email or role', 'error')
    
    return render_template('login.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    """Signup page for new users"""
    if request.method == 'POST':
        role = request.form.get('role', 'Customer')
        name = request.form.get('name')
        email = request.form.get('email')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        
        # Additional fields for Customer (Passenger)
        first_name = request.form.get('first_name')
        last_name = request.form.get('last_name')
        date_of_birth = request.form.get('date_of_birth')
        gender = request.form.get('gender')
        nationality = request.form.get('nationality')
        passport_number = request.form.get('passport_number')
        phone = request.form.get('phone')
        
        # Validation
        if not all([name, email, password, confirm_password]):
            flash('Name, email and password are required', 'error')
            return render_template('signup.html')
        
        # Additional validation for Customer
        if role == 'Customer':
            if not all([first_name, last_name, date_of_birth, gender, nationality, passport_number]):
                flash('All passenger details are required for Customer accounts', 'error')
                return render_template('signup.html')
        
        if password != confirm_password:
            flash('Passwords do not match', 'error')
            return render_template('signup.html')
        
        if len(password) < 4:
            flash('Password must be at least 4 characters', 'error')
            return render_template('signup.html')
        
        conn = get_db_connection()
        if conn:
            cursor = conn.cursor(dictionary=True)
            
            try:
                # Check if email already exists
                cursor.execute("SELECT Email FROM UserEmail WHERE Email = %s", (email,))
                if cursor.fetchone():
                    flash('Email already registered', 'error')
                    cursor.close()
                    conn.close()
                    return render_template('signup.html')
                
                # Check if passport number already exists (for Customer)
                if role == 'Customer':
                    cursor.execute("SELECT PassportNumber FROM Passenger WHERE PassportNumber = %s", (passport_number,))
                    if cursor.fetchone():
                        flash('Passport number already registered', 'error')
                        cursor.close()
                        conn.close()
                        return render_template('signup.html')
                
                # Create user
                cursor.execute("""
                    INSERT INTO User (Role, Name)
                    VALUES (%s, %s)
                """, (role, name))
                
                user_id = cursor.lastrowid
                
                # Create user email with password (plain text)
                cursor.execute("""
                    INSERT INTO UserEmail (UserID, Email, Password)
                    VALUES (%s, %s, %s)
                """, (user_id, email, password))
                
                # If Customer, create Passenger record
                if role == 'Customer':
                    cursor.execute("""
                        INSERT INTO Passenger (FirstName, LastName, DateOfBirth, Gender, Nationality, PassportNumber)
                        VALUES (%s, %s, %s, %s, %s, %s)
                    """, (first_name, last_name, date_of_birth, gender, nationality, passport_number))
                    
                    passenger_id = cursor.lastrowid
                    
                    # Add phone number if provided
                    if phone:
                        cursor.execute("""
                            INSERT INTO PassengerPhone (PassengerID, Phone)
                            VALUES (%s, %s)
                        """, (passenger_id, phone))
                
                conn.commit()
                cursor.close()
                conn.close()
                
                flash('Account created successfully! Please login.', 'success')
                return redirect(url_for('login'))
                
            except Exception as e:
                conn.rollback()
                cursor.close()
                conn.close()
                flash(f'Error creating account: {str(e)}', 'error')
                return render_template('signup.html')
    
    return render_template('signup.html')

@app.route('/logout')
def logout():
    """Logout user"""
    session.clear()
    return redirect(url_for('index'))

# ==================== USER ROUTES ====================

@app.route('/user/dashboard')
def user_dashboard():
    """User dashboard - shows their bookings"""
    if 'user_id' not in session or session.get('role') == 'Admin':
        return redirect(url_for('login'))
    
    user_id = session['user_id']
    conn = get_db_connection()
    
    if conn:
        cursor = conn.cursor(dictionary=True)
        
        # Get user's bookings
        cursor.execute("""
            SELECT 
                b.BookingID,
                b.BookingReference,
                b.Status AS BookingStatus,
                b.TotalAmount,
                b.Currency,
                b.BookedAt,
                p.FirstName,
                p.LastName,
                f.FlightNumber,
                al.Name AS AirlineName,
                fi.DepartureDateTime,
                fi.ArrivalDateTime,
                fi.Status AS FlightStatus,
                orig.City AS OriginCity,
                orig.IATACode AS OriginCode,
                dest.City AS DestCity,
                dest.IATACode AS DestCode,
                fc.CabinClass,
                bp.SeatNumberPrinted
            FROM Booking b
            JOIN Passenger p ON b.PassengerID = p.PassengerID
            JOIN FlightInstance fi ON b.InstanceID = fi.InstanceID
            JOIN Flight f ON fi.FlightID = f.FlightID
            JOIN Airline al ON f.AirlineID = al.AirlineID
            JOIN Airport orig ON f.OriginAirportID = orig.AirportID
            JOIN Airport dest ON f.DestinationAirportID = dest.AirportID
            JOIN FareClass fc ON b.FareClassID = fc.FareClassID
            LEFT JOIN BoardingPass bp ON b.BookingID = bp.BookingID
            WHERE b.UserID = %s
            ORDER BY fi.DepartureDateTime DESC
        """, (user_id,))
        
        bookings = cursor.fetchall()
        cursor.close()
        conn.close()
        
        return render_template('user_dashboard.html', bookings=bookings)
    
    return "Database connection error", 500

@app.route('/user/booking/<int:booking_id>')
def user_booking_detail(booking_id):
    """Detailed view of a specific booking"""
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user_id = session['user_id']
    conn = get_db_connection()
    
    if conn:
        cursor = conn.cursor(dictionary=True)
        
        # Verify this booking belongs to the user
        cursor.execute("""
            SELECT 
                b.*,
                p.FirstName,
                p.LastName,
                p.PassportNumber,
                p.DateOfBirth,
                f.FlightNumber,
                al.Name AS AirlineName,
                fi.DepartureDateTime,
                fi.ArrivalDateTime,
                fi.Gate,
                fi.Status AS FlightStatus,
                orig.Name AS OriginAirport,
                orig.City AS OriginCity,
                orig.IATACode AS OriginCode,
                dest.Name AS DestAirport,
                dest.City AS DestCity,
                dest.IATACode AS DestCode,
                fc.CabinClass,
                fc.Code AS FareCode,
                bp.SeatNumberPrinted,
                bp.BoardingGroup,
                t.TicketNumber,
                pay.Status AS PaymentStatus,
                pay.Method AS PaymentMethod
            FROM Booking b
            JOIN Passenger p ON b.PassengerID = p.PassengerID
            JOIN FlightInstance fi ON b.InstanceID = fi.InstanceID
            JOIN Flight f ON fi.FlightID = f.FlightID
            JOIN Airline al ON f.AirlineID = al.AirlineID
            JOIN Airport orig ON f.OriginAirportID = orig.AirportID
            JOIN Airport dest ON f.DestinationAirportID = dest.AirportID
            JOIN FareClass fc ON b.FareClassID = fc.FareClassID
            LEFT JOIN BoardingPass bp ON b.BookingID = bp.BookingID
            LEFT JOIN Ticket t ON b.BookingID = t.BookingID
            LEFT JOIN Payment pay ON b.BookingID = pay.BookingID
            WHERE b.BookingID = %s AND b.UserID = %s
        """, (booking_id, user_id))
        
        booking = cursor.fetchone()
        
        # Get baggage info
        cursor.execute("""
            SELECT * FROM Baggage WHERE BookingID = %s
        """, (booking_id,))
        
        baggage = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        if booking:
            return render_template('booking_detail.html', booking=booking, baggage=baggage)
        else:
            flash('Booking not found', 'error')
            return redirect(url_for('user_dashboard'))
    
    return "Database connection error", 500

@app.route('/user/cancel-booking/<int:booking_id>', methods=['POST'])
def user_cancel_booking(booking_id):
    """Cancel a booking"""
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user_id = session['user_id']
    conn = get_db_connection()
    
    if conn:
        cursor = conn.cursor(dictionary=True)
        
        # Verify booking belongs to user and get details
        cursor.execute("""
            SELECT b.*, fi.DepartureDateTime
            FROM Booking b
            JOIN FlightInstance fi ON b.InstanceID = fi.InstanceID
            WHERE b.BookingID = %s AND b.UserID = %s AND b.Status != 'Cancelled'
        """, (booking_id, user_id))
        
        booking = cursor.fetchone()
        
        if not booking:
            cursor.close()
            conn.close()
            flash('Booking not found or already cancelled', 'error')
            return redirect(url_for('user_dashboard'))
        
        # Check if flight is in the future (allow cancellation up to 24 hours before)
        from datetime import datetime, timedelta
        if booking['DepartureDateTime'] < datetime.now() + timedelta(hours=24):
            cursor.close()
            conn.close()
            flash('Cannot cancel bookings less than 24 hours before departure', 'error')
            return redirect(url_for('user_booking_detail', booking_id=booking_id))
        
        try:
            # Update booking status to Cancelled
            cursor.execute("""
                UPDATE Booking 
                SET Status = 'Cancelled'
                WHERE BookingID = %s
            """, (booking_id,))
            
            # Update payment status if exists
            cursor.execute("""
                UPDATE Payment 
                SET Status = 'Refunded'
                WHERE BookingID = %s AND Status = 'Success'
            """, (booking_id,))
            
            conn.commit()
            cursor.close()
            conn.close()
            
            flash('Booking cancelled successfully. Refund will be processed within 7-10 business days.', 'success')
            return redirect(url_for('user_dashboard'))
            
        except Exception as e:
            conn.rollback()
            cursor.close()
            conn.close()
            flash(f'Error cancelling booking: {str(e)}', 'error')
            return redirect(url_for('user_booking_detail', booking_id=booking_id))
    
    return "Database connection error", 500

@app.route('/flights/search', methods=['GET', 'POST'])
def search_flights():
    """Search available flights"""
    if request.method == 'POST':
        origin = request.form.get('origin')
        destination = request.form.get('destination')
        date = request.form.get('date')
        passengers = request.form.get('passengers', 1)
        
        conn = get_db_connection()
        if conn:
            cursor = conn.cursor(dictionary=True)
            
            # Search flights
            cursor.execute("""
                SELECT 
                    fi.InstanceID,
                    f.FlightNumber,
                    al.Name AS AirlineName,
                    fi.DepartureDateTime,
                    fi.ArrivalDateTime,
                    f.ScheduledDuration,
                    orig.City AS OriginCity,
                    orig.IATACode AS OriginCode,
                    dest.City AS DestCity,
                    dest.IATACode AS DestCode,
                    ac.SeatCapacity,
                    (ac.SeatCapacity - COUNT(b.BookingID)) AS AvailableSeats,
                    fi.Status
                FROM FlightInstance fi
                JOIN Flight f ON fi.FlightID = f.FlightID
                JOIN Airline al ON f.AirlineID = al.AirlineID
                JOIN Airport orig ON f.OriginAirportID = orig.AirportID
                JOIN Airport dest ON f.DestinationAirportID = dest.AirportID
                JOIN Aircraft ac ON fi.AircraftID = ac.AircraftID
                LEFT JOIN Booking b ON fi.InstanceID = b.InstanceID AND b.Status = 'Confirmed'
                WHERE orig.City LIKE %s 
                AND dest.City LIKE %s
                AND DATE(fi.DepartureDateTime) = %s
                AND fi.Status = 'Scheduled'
                GROUP BY fi.InstanceID
                HAVING AvailableSeats >= %s
                ORDER BY fi.DepartureDateTime
            """, (f'%{origin}%', f'%{destination}%', date, passengers))
            
            flights = cursor.fetchall()
            cursor.close()
            conn.close()
            
            return render_template('flight_results.html', flights=flights, 
                                 origin=origin, destination=destination, 
                                 date=date, passengers=passengers)
    
    return render_template('search_flights.html')

@app.route('/flights/available')
def view_all_available_flights():
    """View all flights in database for customers"""
    from datetime import datetime
    
    conn = get_db_connection()
    
    if conn:
        cursor = conn.cursor(dictionary=True)
        
        # Get ALL flight instances from database
        cursor.execute("""
            SELECT 
                fi.InstanceID,
                f.FlightNumber,
                al.Name AS AirlineName,
                al.IATACode AS AirlineCode,
                fi.DepartureDateTime,
                fi.ArrivalDateTime,
                f.ScheduledDuration,
                orig.City AS OriginCity,
                orig.Name AS OriginAirport,
                orig.IATACode AS OriginCode,
                dest.City AS DestCity,
                dest.Name AS DestAirport,
                dest.IATACode AS DestCode,
                ac.Model AS AircraftModel,
                ac.SeatCapacity,
                COUNT(b.BookingID) AS BookedSeats,
                (ac.SeatCapacity - COUNT(b.BookingID)) AS AvailableSeats,
                ROUND((COUNT(b.BookingID) / ac.SeatCapacity) * 100, 2) AS OccupancyRate,
                fi.Status,
                fi.Gate
            FROM FlightInstance fi
            JOIN Flight f ON fi.FlightID = f.FlightID
            JOIN Airline al ON f.AirlineID = al.AirlineID
            JOIN Airport orig ON f.OriginAirportID = orig.AirportID
            JOIN Airport dest ON f.DestinationAirportID = dest.AirportID
            JOIN Aircraft ac ON fi.AircraftID = ac.AircraftID
            LEFT JOIN Booking b ON fi.InstanceID = b.InstanceID AND b.Status = 'Confirmed'
            GROUP BY fi.InstanceID
            ORDER BY fi.DepartureDateTime DESC
        """)
        
        flights = cursor.fetchall()
        cursor.close()
        conn.close()
        
        return render_template('user_available_flights.html', flights=flights, now=datetime.now())
    
    return "Database connection error", 500

@app.route('/user/book-flight/<int:instance_id>')
def user_book_flight_form(instance_id):
    """Show booking form for a specific flight"""
    if 'user_id' not in session:
        flash('Please login to book flights', 'error')
        return redirect(url_for('login'))
    
    user_id = session['user_id']
    conn = get_db_connection()
    
    if conn:
        cursor = conn.cursor(dictionary=True)
        
        # Get flight details
        cursor.execute("""
            SELECT 
                fi.InstanceID,
                f.FlightNumber,
                al.Name AS AirlineName,
                al.IATACode AS AirlineCode,
                fi.DepartureDateTime,
                fi.ArrivalDateTime,
                fi.Gate,
                orig.City AS OriginCity,
                orig.IATACode AS OriginCode,
                dest.City AS DestCity,
                dest.IATACode AS DestCode,
                ac.SeatCapacity,
                f.ScheduledDuration,
                fi.Status
            FROM FlightInstance fi
            JOIN Flight f ON fi.FlightID = f.FlightID
            JOIN Airline al ON f.AirlineID = al.AirlineID
            JOIN Airport orig ON f.OriginAirportID = orig.AirportID
            JOIN Airport dest ON f.DestinationAirportID = dest.AirportID
            JOIN Aircraft ac ON fi.AircraftID = ac.AircraftID
            WHERE fi.InstanceID = %s AND fi.Status = 'Scheduled'
        """, (instance_id,))
        
        flight = cursor.fetchone()
        
        if not flight:
            cursor.close()
            conn.close()
            flash('Flight not found or not available for booking', 'error')
            return redirect(url_for('search_flights'))
        
        # Get available seats
        cursor.execute("""
            SELECT 
                ac.SeatCapacity,
                COUNT(b.BookingID) AS BookedSeats
            FROM FlightInstance fi
            JOIN Aircraft ac ON fi.AircraftID = ac.AircraftID
            LEFT JOIN Booking b ON fi.InstanceID = b.InstanceID AND b.Status = 'Confirmed'
            WHERE fi.InstanceID = %s
            GROUP BY ac.SeatCapacity
        """, (instance_id,))
        
        capacity_info = cursor.fetchone()
        available_seats = capacity_info['SeatCapacity'] - capacity_info['BookedSeats']
        
        if available_seats <= 0:
            cursor.close()
            conn.close()
            flash('Sorry, this flight is fully booked', 'error')
            return redirect(url_for('search_flights'))
        
        # Get fare classes
        cursor.execute("SELECT * FROM FareClass ORDER BY FareClassID")
        fare_classes = cursor.fetchall()
        
        # Get passengers associated with this user through bookings OR find passenger by matching name
        cursor.execute("""
            SELECT DISTINCT p.*
            FROM Passenger p
            LEFT JOIN Booking b ON p.PassengerID = b.PassengerID
            LEFT JOIN User u ON b.UserID = u.UserID
            WHERE u.UserID = %s
            
            UNION
            
            SELECT p.*
            FROM Passenger p
            JOIN User u ON (p.FirstName = SUBSTRING_INDEX(u.Name, ' ', 1) 
                           OR CONCAT(p.FirstName, ' ', p.LastName) = u.Name)
            WHERE u.UserID = %s
            
            ORDER BY LastName, FirstName
        """, (user_id, user_id))
        
        passengers = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        return render_template('user_book_flight.html', 
                             flight=flight, 
                             fare_classes=fare_classes,
                             passengers=passengers,
                             available_seats=available_seats)
    
    return "Database connection error", 500

@app.route('/user/confirm-booking', methods=['POST'])
def user_confirm_booking():
    """Process flight booking using BookFlight stored procedure"""
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user_id = session['user_id']
    passenger_id = request.form.get('passenger_id')
    instance_id = request.form.get('instance_id')
    fare_class_id = request.form.get('fare_class_id')
    
    # Calculate amount based on fare class (simplified pricing)
    fare_prices = {
        '1': 8500.00,   # Economy Y
        '2': 12500.00,  # Economy B
        '3': 15000.00,  # Premium Economy W
        '4': 74500.00,  # Business J
        '5': 120000.00  # First F
    }
    
    amount = fare_prices.get(fare_class_id, 10000.00)
    currency = 'INR'
    
    conn = get_db_connection()
    if conn:
        cursor = conn.cursor()
        
        try:
            # Call BookFlight stored procedure
            args = [user_id, passenger_id, instance_id, fare_class_id, amount, currency, '']
            result = cursor.callproc('BookFlight', args)
            
            booking_reference = result[6]  # OUT parameter
            
            # Create a payment record
            cursor.execute("""
                INSERT INTO Payment (BookingID, Amount, Currency, Method, Mode, Status, PaidAt, TransactionRef)
                SELECT BookingID, %s, %s, 'Credit Card', 'Online', 'Success', NOW(), 
                       CONCAT('TXN-', BookingReference)
                FROM Booking WHERE BookingReference = %s
            """, (amount, currency, booking_reference))
            
            conn.commit()
            cursor.close()
            conn.close()
            
            flash(f'Booking successful! Your booking reference is: {booking_reference}', 'success')
            return redirect(url_for('user_dashboard'))
            
        except Exception as e:
            conn.rollback()
            cursor.close()
            conn.close()
            flash(f'Error creating booking: {str(e)}', 'error')
            return redirect(url_for('search_flights'))
    
    return "Database connection error", 500

# ==================== ADMIN ROUTES ====================

@app.route('/admin/dashboard')
def admin_dashboard():
    """Admin dashboard with overview"""
    if 'user_id' not in session or session.get('role') != 'Admin':
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    if conn:
        cursor = conn.cursor(dictionary=True)
        
        # Get statistics
        cursor.execute("SELECT COUNT(*) as total FROM Booking")
        total_bookings = cursor.fetchone()['total']
        
        cursor.execute("SELECT COUNT(*) as total FROM Passenger")
        total_passengers = cursor.fetchone()['total']
        
        cursor.execute("SELECT COUNT(*) as total FROM FlightInstance WHERE Status = 'Scheduled'")
        total_flights = cursor.fetchone()['total']
        
        cursor.execute("SELECT SUM(Amount) as total FROM Payment WHERE Status = 'Success'")
        total_revenue = cursor.fetchone()['total'] or 0
        
        cursor.close()
        conn.close()
        
        stats = {
            'bookings': total_bookings,
            'passengers': total_passengers,
            'flights': total_flights,
            'revenue': total_revenue
        }
        
        return render_template('admin_dashboard.html', stats=stats)
    
    return "Database connection error", 500

@app.route('/admin/bookings')
def admin_bookings():
    """Admin view all bookings"""
    if 'user_id' not in session or session.get('role') != 'Admin':
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    if conn:
        cursor = conn.cursor(dictionary=True)
        
        cursor.execute("""
            SELECT 
                b.BookingID,
                b.BookingReference,
                b.Status,
                b.TotalAmount,
                b.BookedAt,
                u.Name AS UserName,
                p.FirstName,
                p.LastName,
                f.FlightNumber,
                al.Name AS AirlineName,
                fi.DepartureDateTime
            FROM Booking b
            JOIN User u ON b.UserID = u.UserID
            JOIN Passenger p ON b.PassengerID = p.PassengerID
            JOIN FlightInstance fi ON b.InstanceID = fi.InstanceID
            JOIN Flight f ON fi.FlightID = f.FlightID
            JOIN Airline al ON f.AirlineID = al.AirlineID
            ORDER BY b.BookedAt DESC
        """)
        
        bookings = cursor.fetchall()
        cursor.close()
        conn.close()
        
        return render_template('admin_bookings.html', bookings=bookings)
    
    return "Database connection error", 500

@app.route('/admin/flights')
def admin_flights():
    """Admin view all flights"""
    if 'user_id' not in session or session.get('role') != 'Admin':
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    if conn:
        cursor = conn.cursor(dictionary=True)
        
        cursor.execute("""
            SELECT 
                fi.InstanceID,
                f.FlightNumber,
                al.Name AS AirlineName,
                orig.City AS OriginCity,
                dest.City AS DestCity,
                fi.DepartureDateTime,
                fi.ArrivalDateTime,
                fi.Status,
                fi.Gate,
                ac.Model,
                ac.SeatCapacity
            FROM FlightInstance fi
            JOIN Flight f ON fi.FlightID = f.FlightID
            JOIN Airline al ON f.AirlineID = al.AirlineID
            JOIN Airport orig ON f.OriginAirportID = orig.AirportID
            JOIN Airport dest ON f.DestinationAirportID = dest.AirportID
            JOIN Aircraft ac ON fi.AircraftID = ac.AircraftID
            ORDER BY fi.DepartureDateTime DESC
        """)
        
        flights = cursor.fetchall()
        cursor.close()
        conn.close()
        
        return render_template('admin_flights.html', flights=flights)
    
    return "Database connection error", 500

@app.route('/admin/passengers')
def admin_passengers():
    """Admin view all passengers"""
    if 'user_id' not in session or session.get('role') != 'Admin':
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    if conn:
        cursor = conn.cursor(dictionary=True)
        
        cursor.execute("""
            SELECT 
                p.*,
                COUNT(DISTINCT b.BookingID) AS TotalBookings
            FROM Passenger p
            LEFT JOIN Booking b ON p.PassengerID = b.PassengerID
            GROUP BY p.PassengerID
            ORDER BY p.LastName, p.FirstName
        """)
        
        passengers = cursor.fetchall()
        cursor.close()
        conn.close()
        
        return render_template('admin_passengers.html', passengers=passengers)
    
    return "Database connection error", 500

@app.route('/admin/revenue')
def admin_revenue():
    """Admin revenue analytics"""
    if 'user_id' not in session or session.get('role') != 'Admin':
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    if conn:
        cursor = conn.cursor(dictionary=True)
        
        # Revenue by airline
        cursor.execute("""
            SELECT 
                al.Name AS AirlineName,
                COUNT(b.BookingID) AS TotalBookings,
                SUM(p.Amount) AS TotalRevenue
            FROM Airline al
            LEFT JOIN Flight f ON al.AirlineID = f.AirlineID
            LEFT JOIN FlightInstance fi ON f.FlightID = fi.FlightID
            LEFT JOIN Booking b ON fi.InstanceID = b.InstanceID
            LEFT JOIN Payment p ON b.BookingID = p.BookingID AND p.Status = 'Success'
            GROUP BY al.AirlineID
            ORDER BY TotalRevenue DESC
        """)
        
        revenue_data = cursor.fetchall()
        cursor.close()
        conn.close()
        
        return render_template('admin_revenue.html', revenue_data=revenue_data)
    
    return "Database connection error", 500

@app.route('/admin/create-flight', methods=['GET', 'POST'])
def admin_create_flight():
    """Create new flight and flight instance"""
    if 'user_id' not in session or session.get('role') != 'Admin':
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        airline_id = request.form.get('airline_id')
        origin_airport_id = request.form.get('origin_airport_id')
        dest_airport_id = request.form.get('dest_airport_id')
        flight_number = request.form.get('flight_number')
        scheduled_duration = request.form.get('scheduled_duration')
        aircraft_id = request.form.get('aircraft_id')
        departure_datetime = request.form.get('departure_datetime')
        arrival_datetime = request.form.get('arrival_datetime')
        gate = request.form.get('gate')
        
        conn = get_db_connection()
        if conn:
            cursor = conn.cursor()
            
            try:
                # Check if flight number already exists
                cursor.execute("SELECT FlightID FROM Flight WHERE FlightNumber = %s", (flight_number,))
                existing_flight = cursor.fetchone()
                
                if existing_flight:
                    flight_id = existing_flight[0]
                else:
                    # Create new flight
                    cursor.execute("""
                        INSERT INTO Flight (AirlineID, OriginAirportID, DestinationAirportID, 
                                          FlightNumber, ScheduledDuration)
                        VALUES (%s, %s, %s, %s, %s)
                    """, (airline_id, origin_airport_id, dest_airport_id, flight_number, scheduled_duration))
                    
                    flight_id = cursor.lastrowid
                
                # Create flight instance
                cursor.execute("""
                    INSERT INTO FlightInstance (FlightID, AircraftID, DepartureDateTime, 
                                               ArrivalDateTime, Status, Gate)
                    VALUES (%s, %s, %s, %s, 'Scheduled', %s)
                """, (flight_id, aircraft_id, departure_datetime, arrival_datetime, gate))
                
                conn.commit()
                cursor.close()
                conn.close()
                
                flash(f'Flight {flight_number} created successfully!', 'success')
                return redirect(url_for('admin_flights'))
                
            except Exception as e:
                conn.rollback()
                cursor.close()
                conn.close()
                flash(f'Error creating flight: {str(e)}', 'error')
    
    # Get data for dropdowns
    conn = get_db_connection()
    airlines = []
    airports = []
    aircraft = []
    
    if conn:
        cursor = conn.cursor(dictionary=True)
        
        cursor.execute("SELECT AirlineID, Name, IATACode FROM Airline ORDER BY Name")
        airlines = cursor.fetchall()
        
        cursor.execute("SELECT AirportID, Name, City, IATACode FROM Airport ORDER BY City")
        airports = cursor.fetchall()
        
        cursor.execute("""
            SELECT ac.AircraftID, ac.Model, ac.Registration, ac.SeatCapacity, al.Name AS AirlineName
            FROM Aircraft ac
            JOIN Airline al ON ac.AirlineID = al.AirlineID
            ORDER BY al.Name, ac.Model
        """)
        aircraft = cursor.fetchall()
        
        cursor.close()
        conn.close()
    
    return render_template('admin_create_flight.html',
                         airlines=airlines,
                         airports=airports,
                         aircraft=aircraft)

@app.route('/admin/cancel-flight/<int:instance_id>', methods=['POST'])
def admin_cancel_flight(instance_id):
    """Cancel a flight instance"""
    if 'user_id' not in session or session.get('role') != 'Admin':
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    if conn:
        cursor = conn.cursor(dictionary=True)
        
        try:
            # Get flight details
            cursor.execute("""
                SELECT fi.*, f.FlightNumber
                FROM FlightInstance fi
                JOIN Flight f ON fi.FlightID = f.FlightID
                WHERE fi.InstanceID = %s
            """, (instance_id,))
            
            flight_instance = cursor.fetchone()
            
            if not flight_instance:
                flash('Flight instance not found', 'error')
                return redirect(url_for('admin_flights'))
            
            # Update flight instance status
            cursor.execute("""
                UPDATE FlightInstance 
                SET Status = 'Cancelled'
                WHERE InstanceID = %s
            """, (instance_id,))
            
            # Cancel all bookings for this flight
            cursor.execute("""
                UPDATE Booking 
                SET Status = 'Cancelled'
                WHERE InstanceID = %s AND Status != 'Cancelled'
            """, (instance_id,))
            
            affected_bookings = cursor.rowcount
            
            # Refund all payments for cancelled bookings
            cursor.execute("""
                UPDATE Payment p
                JOIN Booking b ON p.BookingID = b.BookingID
                SET p.Status = 'Refunded'
                WHERE b.InstanceID = %s AND p.Status = 'Success'
            """, (instance_id,))
            
            conn.commit()
            cursor.close()
            conn.close()
            
            flash(f'Flight {flight_instance["FlightNumber"]} cancelled successfully! {affected_bookings} bookings were cancelled and refunded.', 'success')
            return redirect(url_for('admin_flights'))
            
        except Exception as e:
            conn.rollback()
            cursor.close()
            conn.close()
            flash(f'Error cancelling flight: {str(e)}', 'error')
            return redirect(url_for('admin_flights'))
    
    return "Database connection error", 500

@app.route('/admin/flights/available')
def admin_flights_availability():
    """View all flights with availability details"""
    if 'user_id' not in session or session.get('role') != 'Admin':
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    if conn:
        cursor = conn.cursor(dictionary=True)
        
        cursor.execute("""
            SELECT 
                fi.InstanceID,
                f.FlightNumber,
                al.Name AS AirlineName,
                orig.City AS OriginCity,
                orig.IATACode AS OriginCode,
                dest.City AS DestCity,
                dest.IATACode AS DestCode,
                fi.DepartureDateTime,
                fi.ArrivalDateTime,
                fi.Status,
                fi.Gate,
                ac.Model,
                ac.SeatCapacity,
                COUNT(b.BookingID) AS BookedSeats,
                (ac.SeatCapacity - COUNT(b.BookingID)) AS AvailableSeats,
                ROUND((COUNT(b.BookingID) / ac.SeatCapacity) * 100, 2) AS OccupancyRate
            FROM FlightInstance fi
            JOIN Flight f ON fi.FlightID = f.FlightID
            JOIN Airline al ON f.AirlineID = al.AirlineID
            JOIN Airport orig ON f.OriginAirportID = orig.AirportID
            JOIN Airport dest ON f.DestinationAirportID = dest.AirportID
            JOIN Aircraft ac ON fi.AircraftID = ac.AircraftID
            LEFT JOIN Booking b ON fi.InstanceID = b.InstanceID AND b.Status = 'Confirmed'
            GROUP BY fi.InstanceID
            ORDER BY fi.DepartureDateTime DESC
        """)
        
        flights = cursor.fetchall()
        cursor.close()
        conn.close()
        
        return render_template('admin_flights_availability.html', flights=flights)
    
    return "Database connection error", 500

# ==================== STORED PROCEDURES & FUNCTIONS ROUTES ====================

@app.route('/admin/procedures')
def admin_procedures():
    """Admin page to test stored procedures and functions"""
    if 'user_id' not in session or session.get('role') != 'Admin':
        return redirect(url_for('login'))
    
    return render_template('admin_procedures.html')

@app.route('/admin/passenger-ages')
def admin_passenger_ages():
    """Display passengers with calculated ages using function"""
    if 'user_id' not in session or session.get('role') != 'Admin':
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    if conn:
        cursor = conn.cursor(dictionary=True)
        
        # Use the GetPassengerAge function
        cursor.execute("""
            SELECT 
                PassengerID, 
                FirstName, 
                LastName,
                DateOfBirth,
                Gender,
                Nationality,
                GetPassengerAge(PassengerID) AS Age
            FROM Passenger
            ORDER BY LastName, FirstName
        """)
        
        passengers = cursor.fetchall()
        cursor.close()
        conn.close()
        
        return render_template('admin_passenger_ages.html', passengers=passengers)
    
    return "Database connection error", 500

@app.route('/admin/baggage-weights')
def admin_baggage_weights():
    """Display bookings with total baggage weights using function"""
    if 'user_id' not in session or session.get('role') != 'Admin':
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    if conn:
        cursor = conn.cursor(dictionary=True)
        
        # Use the GetTotalBaggageWeight function
        cursor.execute("""
            SELECT 
                b.BookingID,
                b.BookingReference,
                p.FirstName,
                p.LastName,
                f.FlightNumber,
                GetTotalBaggageWeight(b.BookingID) AS TotalWeight
            FROM Booking b
            JOIN Passenger p ON b.PassengerID = p.PassengerID
            JOIN FlightInstance fi ON b.InstanceID = fi.InstanceID
            JOIN Flight f ON fi.FlightID = f.FlightID
            ORDER BY b.BookingID
        """)
        
        bookings = cursor.fetchall()
        cursor.close()
        conn.close()
        
        return render_template('admin_baggage_weights.html', bookings=bookings)
    
    return "Database connection error", 500

@app.route('/admin/international-flights')
def admin_international_flights():
    """Display flights with international status using function"""
    if 'user_id' not in session or session.get('role') != 'Admin':
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    if conn:
        cursor = conn.cursor(dictionary=True)
        
        # Use the IsInternationalFlight function
        cursor.execute("""
            SELECT 
                f.FlightID,
                f.FlightNumber,
                al.Name AS AirlineName,
                orig.City AS OriginCity,
                orig.Country AS OriginCountry,
                dest.City AS DestCity,
                dest.Country AS DestCountry,
                IsInternationalFlight(f.FlightID) AS IsInternational
            FROM Flight f
            JOIN Airline al ON f.AirlineID = al.AirlineID
            JOIN Airport orig ON f.OriginAirportID = orig.AirportID
            JOIN Airport dest ON f.DestinationAirportID = dest.AirportID
            ORDER BY f.FlightNumber
        """)
        
        flights = cursor.fetchall()
        cursor.close()
        conn.close()
        
        return render_template('admin_international_flights.html', flights=flights)
    
    return "Database connection error", 500

@app.route('/admin/flight-occupancy/<int:instance_id>')
def admin_flight_occupancy_detail(instance_id):
    """Display detailed flight occupancy using stored procedure"""
    if 'user_id' not in session or session.get('role') != 'Admin':
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    if conn:
        cursor = conn.cursor(dictionary=True)
        
        # Call GetFlightOccupancy stored procedure
        cursor.callproc('GetFlightOccupancy', [instance_id])
        
        occupancy = None
        for result in cursor.stored_results():
            occupancy = result.fetchone()
        
        cursor.close()
        conn.close()
        
        if occupancy:
            return render_template('admin_flight_occupancy.html', occupancy=occupancy, instance_id=instance_id)
        else:
            flash('Flight instance not found', 'error')
            return redirect(url_for('admin_flights'))
    
    return "Database connection error", 500

@app.route('/admin/airline-revenue-report', methods=['GET', 'POST'])
def admin_airline_revenue_report():
    """Generate airline revenue report using stored procedure"""
    if 'user_id' not in session or session.get('role') != 'Admin':
        return redirect(url_for('login'))
    
    revenue_data = None
    airline_name = None
    
    if request.method == 'POST':
        airline_id = request.form.get('airline_id')
        start_date = request.form.get('start_date')
        end_date = request.form.get('end_date')
        
        conn = get_db_connection()
        if conn:
            cursor = conn.cursor(dictionary=True)
            
            # Get airline name
            cursor.execute("SELECT Name FROM Airline WHERE AirlineID = %s", (airline_id,))
            airline = cursor.fetchone()
            airline_name = airline['Name'] if airline else 'Unknown'
            
            # Call GetAirlineRevenue stored procedure
            cursor.callproc('GetAirlineRevenue', [airline_id, start_date, end_date])
            
            for result in cursor.stored_results():
                revenue_data = result.fetchone()
            
            cursor.close()
            conn.close()
    
    # Get list of airlines for the form
    conn = get_db_connection()
    airlines = []
    if conn:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT AirlineID, Name FROM Airline ORDER BY Name")
        airlines = cursor.fetchall()
        cursor.close()
        conn.close()
    
    return render_template('admin_revenue_report.html', 
                         airlines=airlines, 
                         revenue_data=revenue_data,
                         airline_name=airline_name)

@app.route('/admin/create-booking', methods=['GET', 'POST'])
def admin_create_booking():
    """Create new booking using BookFlight stored procedure"""
    if 'user_id' not in session or session.get('role') != 'Admin':
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        user_id = request.form.get('user_id')
        passenger_id = request.form.get('passenger_id')
        instance_id = request.form.get('instance_id')
        fare_class_id = request.form.get('fare_class_id')
        amount = request.form.get('amount')
        currency = request.form.get('currency', 'INR')
        
        conn = get_db_connection()
        if conn:
            cursor = conn.cursor()
            
            try:
                # Call BookFlight stored procedure
                args = [user_id, passenger_id, instance_id, fare_class_id, amount, currency, 0]
                result = cursor.callproc('BookFlight', args)
                
                booking_reference = result[6]  # OUT parameter
                
                conn.commit()
                cursor.close()
                conn.close()
                
                flash(f'Booking created successfully! Reference: {booking_reference}', 'success')
                return redirect(url_for('admin_bookings'))
                
            except Exception as e:
                conn.rollback()
                cursor.close()
                conn.close()
                flash(f'Error creating booking: {str(e)}', 'error')
    
    # Get data for form dropdowns
    conn = get_db_connection()
    users = []
    passengers = []
    instances = []
    fare_classes = []
    
    if conn:
        cursor = conn.cursor(dictionary=True)
        
        cursor.execute("SELECT UserID, Name, Role FROM User WHERE Role != 'Admin' ORDER BY Name")
        users = cursor.fetchall()
        
        cursor.execute("SELECT PassengerID, FirstName, LastName FROM Passenger ORDER BY LastName")
        passengers = cursor.fetchall()
        
        cursor.execute("""
            SELECT fi.InstanceID, f.FlightNumber, al.Name AS AirlineName,
                   fi.DepartureDateTime, fi.Status
            FROM FlightInstance fi
            JOIN Flight f ON fi.FlightID = f.FlightID
            JOIN Airline al ON f.AirlineID = al.AirlineID
            WHERE fi.Status = 'Scheduled'
            ORDER BY fi.DepartureDateTime
        """)
        instances = cursor.fetchall()
        
        cursor.execute("SELECT FareClassID, Code, CabinClass FROM FareClass ORDER BY Code")
        fare_classes = cursor.fetchall()
        
        cursor.close()
        conn.close()
    
    return render_template('admin_create_booking.html',
                         users=users,
                         passengers=passengers,
                         instances=instances,
                         fare_classes=fare_classes)

# ==================== API ENDPOINTS ====================

@app.route('/api/flight-occupancy/<int:instance_id>')
def api_flight_occupancy(instance_id):
    """API endpoint to get flight occupancy"""
    conn = get_db_connection()
    if conn:
        cursor = conn.cursor(dictionary=True)
        cursor.callproc('GetFlightOccupancy', [instance_id])
        
        for result in cursor.stored_results():
            data = result.fetchone()
        
        cursor.close()
        conn.close()
        
        return jsonify(data if data else {})
    
    return jsonify({'error': 'Database connection failed'}), 500

if __name__ == '__main__':
    app.run(debug=True, port=5000)