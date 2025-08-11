from flask import Flask, render_template, request, redirect, flash, url_for,session
import time
import mysql.connector
from mysql.connector import Error
from datetime import datetime, timedelta
import traceback
import re




app = Flask(__name__)
app.secret_key = 'layan1234'


def get_db_connection():
    try:
        conn = mysql.connector.connect(
            host="localhost",
            user="root",
            password="layan1234",
            database="furniture_store_normalized"
        )
        print("✅ Database connection successful!")
        return conn
    except Error as e:
        flash(f"Database connection failed: {str(e)}", "error")
        print(f"❌ Database connection failed: {str(e)}")
        return None


# Helper function to execute queries safely
def execute_query(query, params=None, fetch=True):
    conn = get_db_connection()
    if not conn:
        return None

    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(query, params or ())

        if fetch:
            result = cursor.fetchall()
        else:
            conn.commit()
            result = cursor.rowcount

        return result
    except Error as e:
        print(f"❌ Query execution failed: {str(e)}")
        flash(f"Query execution failed: {str(e)}", "error")
        return None
    finally:
        if conn.is_connected():
            cursor.close()
            conn.close()


@app.route('/')
def home():
    return render_template('base.html')









@app.route('/product_analytics', methods=['GET', 'POST'])
def product_analytics():
    data = {}
    supplier_id = None

    # Handle CRUD operations
    if request.method == 'POST':
        print("=== POST REQUEST DEBUG ===")
        print(f"Form data: {dict(request.form)}")
        print(f"Form keys: {list(request.form.keys())}")

        # Check which button was pressed
        if 'add_product' in request.form:
            print("✅ ADD PRODUCT button detected")
        elif 'update_product' in request.form:
            print("✅ UPDATE PRODUCT button detected")
        elif 'delete_product' in request.form:
            print("✅ DELETE PRODUCT button detected")
        elif 'supplier_id' in request.form:
            print("✅ SUPPLIER FILTER detected")
        else:
            print("❌ NO OPERATION DETECTED")

    if request.method == 'POST':
        if 'add_product' in request.form:
            # Add new product
            name = request.form.get('product_name')
            category_id = request.form.get('category_id')
            material = request.form.get('material')
            price = request.form.get('price')

            if not name or not category_id or not price:
                flash("Name, category, and price are required fields.", "error")
            else:
                try:
                    price = float(price)
                    add_query = """
                        INSERT INTO Product (Name, Category_ID, Material, Price)
                        VALUES (%s, %s, %s, %s)
                    """
                    result = execute_query(add_query, (name, category_id, material, price), fetch=False)
                    if result is not None and result > 0:
                        flash(f"Product '{name}' added successfully!", "success")
                        # Redirect to show updated data immediately
                        return redirect(url_for('product_analytics'))
                    else:
                        flash("Failed to add product.", "error")
                except ValueError:
                    flash("Invalid price format.", "error")

        elif 'update_product' in request.form:
            # Update existing product
            product_id = request.form.get('product_id')
            name = request.form.get('update_name')
            category_id = request.form.get('update_category_id')
            material = request.form.get('update_material')
            price = request.form.get('update_price')

            if not product_id or not name or not category_id or not price:
                flash("All fields are required for update.", "error")
            else:
                try:
                    price = float(price)
                    # Check if product exists first
                    check_query = "SELECT Name FROM Product WHERE Product_ID = %s"
                    existing = execute_query(check_query, (product_id,))

                    if not existing:
                        flash("Product not found.", "error")
                    else:
                        update_query = """
                            UPDATE Product 
                            SET Name = %s, Category_ID = %s, Material = %s, Price = %s
                            WHERE Product_ID = %s
                        """
                        result = execute_query(update_query, (name, category_id, material, price, product_id),
                                               fetch=False)
                        if result is not None and result > 0:
                            flash(f"Product '{name}' updated successfully!", "success")
                            # Force cache busting with timestamp
                            import time
                            return redirect(url_for('product_analytics'))
                        else:
                            flash("Failed to update product or no changes made.", "error")
                except ValueError:
                    flash("Invalid price format.", "error")

        elif 'delete_product' in request.form:
            # Delete product
            product_id = request.form.get('delete_product_id')

            if not product_id:
                flash("Product ID is required for deletion.", "error")
            else:
                # Check if product has order details first
                check_orders_query = "SELECT COUNT(*) as order_count FROM Order_Details WHERE Product_ID = %s"
                order_result = execute_query(check_orders_query, (product_id,))

                if order_result and order_result[0]['order_count'] > 0:
                    flash("Cannot delete product with existing orders. Please handle orders first.", "error")
                else:
                    # Check if product exists and get name
                    check_product_query = "SELECT Name FROM Product WHERE Product_ID = %s"
                    product_exists = execute_query(check_product_query, (product_id,))

                    if not product_exists:
                        flash("Product not found.", "error")
                    else:
                        product_name = product_exists[0]['Name']

                        # Delete from inventory first (if exists)
                        delete_inventory_query = "DELETE FROM Inventory WHERE Product_ID = %s"
                        execute_query(delete_inventory_query, (product_id,), fetch=False)

                        # Delete from supplier_product (if exists)
                        delete_supplier_query = "DELETE FROM Supplier_Product WHERE Product_ID = %s"
                        execute_query(delete_supplier_query, (product_id,), fetch=False)

                        # Delete the product
                        delete_query = "DELETE FROM Product WHERE Product_ID = %s"
                        result = execute_query(delete_query, (product_id,), fetch=False)
                        if result is not None and result > 0:
                            flash(f"Product '{product_name}' deleted successfully!", "success")
                            # Force cache busting with timestamp
                            import time
                            return redirect(url_for('product_analytics'))
                        else:
                            flash("Failed to delete product.", "error")

        # Handle supplier filter - Only when it's a supplier filter request
        elif 'supplier_id' in request.form:
            supplier_id = request.form.get('supplier_id')
            # Don't redirect here, we want to load data with the filter applied

    # LOAD ALL DATA - This section runs for both GET and POST requests
    # Get all products for the forms and display
    all_products_query = """
        SELECT p.Product_ID, p.Name, p.Category_ID, pc.Category_Name, p.Material, p.Price
        FROM Product p
        JOIN Product_Category pc ON p.Category_ID = pc.Category_ID
        ORDER BY p.Name
    """
    data['all_products'] = execute_query(all_products_query)

    # Get categories for dropdown
    categories_query = "SELECT Category_ID, Category_Name FROM Product_Category ORDER BY Category_Name"
    data['categories'] = execute_query(categories_query)

    # Products by supplier (if supplier selected)
    if supplier_id:
        supplier_query = """
            SELECT p.Product_ID, p.Name as Product_Name, p.Material, p.Price, 
                   s.Name as Supplier_Name, pc.Category_Name
            FROM Product p
            JOIN Supplier_Product sp ON p.Product_ID = sp.Product_ID
            JOIN Supplier s ON sp.Supplier_ID = s.Supplier_ID
            JOIN Product_Category pc ON p.Category_ID = pc.Category_ID
            WHERE s.Supplier_ID = %s
            ORDER BY p.Price ASC
        """
        data['supplier_products'] = execute_query(supplier_query, (supplier_id,))

    # Out of stock products
    out_of_stock_query = """
        SELECT DISTINCT p.Product_ID, p.Name as Product_Name, pc.Category_Name, p.Price
        FROM Product p
        JOIN Product_Category pc ON p.Category_ID = pc.Category_ID
        LEFT JOIN Inventory i ON p.Product_ID = i.Product_ID
        WHERE i.Product_ID IS NULL OR i.Quantity = 0 OR i.Quantity IS NULL
        ORDER BY p.Name
    """
    data['out_of_stock'] = execute_query(out_of_stock_query)

    # Most expensive by category
    expensive_query = """
        SELECT pc.Category_Name, p.Name as Product_Name, p.Price, p.Material
        FROM Product p
        JOIN Product_Category pc ON p.Category_ID = pc.Category_ID
        WHERE p.Price = (
            SELECT MAX(p2.Price)
            FROM Product p2
            WHERE p2.Category_ID = p.Category_ID
        )
        ORDER BY pc.Category_Name
    """
    data['most_expensive'] = execute_query(expensive_query)

    # Best selling products
    best_selling_query = """
        SELECT p.Product_ID, p.Name as Product_Name, pc.Category_Name, p.Price,
               SUM(od.Quantity) as Total_Sold
        FROM Product p
        JOIN Order_Details od ON p.Product_ID = od.Product_ID
        JOIN Product_Category pc ON p.Category_ID = pc.Category_ID
        GROUP BY p.Product_ID, p.Name, pc.Category_Name, p.Price
        ORDER BY Total_Sold DESC
        LIMIT 5
    """
    data['best_selling'] = execute_query(best_selling_query)

    # Get suppliers for dropdown
    suppliers_query = "SELECT Supplier_ID, Name FROM Supplier ORDER BY Name"
    data['suppliers'] = execute_query(suppliers_query)
    data['selected_supplier'] = supplier_id

    return render_template('product_analytics.html', data=data)




@app.route('/inventory_center', methods=['GET', 'POST'])
def inventory_center():
    data = {}

    # Handle stock update
    if request.method == 'POST' and 'update_stock' in request.form:
        product_id = request.form.get('product_id')
        warehouse_id = request.form.get('warehouse_id')
        quantity_change = int(request.form.get('quantity_change'))

        update_query = """
            UPDATE Inventory 
            SET Quantity = Quantity + %s, Last_Stock_Update = NOW()
            WHERE Product_ID = %s AND Warehouse_ID = %s
        """
        result = execute_query(update_query, (quantity_change, product_id, warehouse_id), fetch=False)

        if result and result > 0:
            flash(f"Stock updated successfully! Changed by {quantity_change} units.", "success")
        else:
            flash("No inventory record found to update.", "error")

    # 1. Warehouse totals
    warehouse_query = """
        SELECT w.Warehouse_ID, w.Location, w.Capacity, 
               COALESCE(SUM(i.Quantity), 0) as Total_Products,
               b.Location as Branch_Location
        FROM Warehouse w
        LEFT JOIN Inventory i ON w.Warehouse_ID = i.Warehouse_ID
        LEFT JOIN Branch b ON w.Branch_ID = b.Branch_ID
        GROUP BY w.Warehouse_ID, w.Location, w.Capacity, b.Location
        ORDER BY w.Warehouse_ID
    """
    data['warehouses'] = execute_query(warehouse_query)

    # 2. Current inventory
    inventory_query = """
        SELECT i.Product_ID, p.Name as Product_Name, i.Warehouse_ID, w.Location,
               i.Quantity, i.Last_Stock_Update, pc.Category_Name
        FROM Inventory i
        JOIN Product p ON i.Product_ID = p.Product_ID
        JOIN Warehouse w ON i.Warehouse_ID = w.Warehouse_ID
        JOIN Product_Category pc ON p.Category_ID = pc.Category_ID
        ORDER BY w.Location, p.Name
    """
    data['inventory'] = execute_query(inventory_query)

    # 3. Low stock items (quantity < 10)
    low_stock_query = """
        SELECT i.Product_ID, p.Name as Product_Name, w.Location, i.Quantity,
               pc.Category_Name
        FROM Inventory i
        JOIN Product p ON i.Product_ID = p.Product_ID
        JOIN Warehouse w ON i.Warehouse_ID = w.Warehouse_ID
        JOIN Product_Category pc ON p.Category_ID = pc.Category_ID
        WHERE i.Quantity < 10
        ORDER BY i.Quantity ASC
    """
    data['low_stock'] = execute_query(low_stock_query)

    # Get products and warehouses for forms
    products_query = "SELECT Product_ID, Name FROM Product ORDER BY Name"
    warehouses_query = "SELECT Warehouse_ID, Location FROM Warehouse ORDER BY Location"
    data['products'] = execute_query(products_query)
    data['warehouses_list'] = execute_query(warehouses_query)

    return render_template('inventory_center.html', data=data)


@app.route('/customer_analytics', methods=['GET', 'POST'])
def customer_analytics():
    data = {}

    # Handle CRUD operations
    if request.method == 'POST':
        if 'add_customer' in request.form:
            # Add new customer
            name = request.form.get('customer_name')
            email = request.form.get('customer_email')
            phone = request.form.get('customer_phone')
            address = request.form.get('customer_address')

            if not name or not email:
                flash("Name and email are required fields.", "error")
            else:
                add_query = """
                    INSERT INTO Customer (Name, Email, Phone_Number, Address)
                    VALUES (%s, %s, %s, %s)
                """
                result = execute_query(add_query, (name, email, phone, address), fetch=False)
                if result is not None and result > 0:
                    flash(f"Customer '{name}' added successfully!", "success")
                    return redirect(url_for('customer_analytics'))  # ADD THIS LINE
                else:
                    flash("Failed to add customer. Email might already exist.", "error")

        elif 'update_customer' in request.form:
            # Update existing customer
            customer_id = request.form.get('customer_id')
            name = request.form.get('update_name')
            email = request.form.get('update_email')
            phone = request.form.get('update_phone')
            address = request.form.get('update_address')

            print(f"🔍 Updating customer ID: {customer_id}")
            print(f"📝 New values: name={name}, email={email}, phone={phone}, address={address}")

            if not customer_id or not name or not email:
                flash("Customer ID, name, and email are required for update.", "error")
            else:
                # Check if customer exists first
                check_query = "SELECT Name FROM Customer WHERE Customer_ID = %s"
                existing = execute_query(check_query, (customer_id,))

                if not existing:
                    flash("Customer not found.", "error")
                else:
                    update_query = """
                        UPDATE Customer 
                        SET Name = %s, Email = %s, Phone_Number = %s, Address = %s
                        WHERE Customer_ID = %s
                    """
                    result = execute_query(update_query, (name, email, phone, address, customer_id), fetch=False)
                    if result is not None and result > 0:
                        flash(f"Customer '{name}' updated successfully!", "success")
                        return redirect(url_for('customer_analytics'))  # ADD THIS LINE
                    else:
                        flash("Failed to update customer. Email might already exist or no changes made.", "error")

        elif 'delete_customer' in request.form:
            # Delete customer
            customer_id = request.form.get('delete_customer_id')

            print(f"🗑️ Attempting to delete customer ID: {customer_id}")

            if not customer_id:
                flash("Customer ID is required for deletion.", "error")
            else:
                # Check if customer has orders first
                check_orders_query = "SELECT COUNT(*) as order_count FROM CustomerOrder WHERE Customer_ID = %s"
                order_result = execute_query(check_orders_query, (customer_id,))

                if order_result and order_result[0]['order_count'] > 0:
                    flash("Cannot delete customer with existing orders. Please handle orders first.", "error")
                else:
                    # Check if customer exists first
                    check_customer_query = "SELECT Name FROM Customer WHERE Customer_ID = %s"
                    customer_exists = execute_query(check_customer_query, (customer_id,))

                    if not customer_exists:
                        flash("Customer not found.", "error")
                    else:
                        customer_name = customer_exists[0]['Name']
                        delete_query = "DELETE FROM Customer WHERE Customer_ID = %s"
                        result = execute_query(delete_query, (customer_id,), fetch=False)
                        if result is not None and result > 0:
                            flash(f"Customer '{customer_name}' deleted successfully!", "success")
                            return redirect(url_for('customer_analytics'))  # ADD THIS LINE
                        else:
                            flash("Failed to delete customer.", "error")

    # Get all customers for the forms
    all_customers_query = """
        SELECT Customer_ID, Name, Email, Phone_Number, Address
        FROM Customer
        ORDER BY Name
    """
    data['all_customers'] = execute_query(all_customers_query)

    # 1. Customers with orders
    customers_with_orders_query = """
        SELECT DISTINCT c.Customer_ID, c.Name, c.Email, c.Phone_Number, c.Address,
               COUNT(co.Order_ID) as Total_Orders,
               SUM(co.Total_Price) as Total_Spent
        FROM Customer c
        JOIN CustomerOrder co ON c.Customer_ID = co.Customer_ID
        GROUP BY c.Customer_ID, c.Name, c.Email, c.Phone_Number, c.Address
        ORDER BY Total_Spent DESC
    """
    data['customers_with_orders'] = execute_query(customers_with_orders_query)

    # 2. Frequent customers (>5 orders)
    frequent_query = """
        SELECT c.Customer_ID, c.Name, c.Email, c.Phone_Number, c.Address,
               COUNT(co.Order_ID) as Total_Orders,
               SUM(co.Total_Price) as Total_Spent
        FROM Customer c
        JOIN CustomerOrder co ON c.Customer_ID = co.Customer_ID
        GROUP BY c.Customer_ID, c.Name, c.Email, c.Phone_Number, c.Address
        HAVING COUNT(co.Order_ID) > 5
        ORDER BY Total_Orders DESC, c.Name
    """
    data['frequent_customers'] = execute_query(frequent_query)

    # 3. Inactive customers this month
    current_month_start = datetime.now().replace(day=1)
    last_month_end = current_month_start - timedelta(days=1)
    last_month_start = last_month_end.replace(day=1)

    inactive_query = """
        SELECT DISTINCT c.Customer_ID, c.Name, c.Email, c.Phone_Number,
               MAX(co.Order_Date) as Last_Order_Date
        FROM Customer c
        JOIN CustomerOrder co ON c.Customer_ID = co.Customer_ID
        WHERE co.Order_Date >= %s AND co.Order_Date <= %s
        AND c.Customer_ID NOT IN (
            SELECT DISTINCT co2.Customer_ID
            FROM CustomerOrder co2
            WHERE co2.Order_Date >= %s
        )
        GROUP BY c.Customer_ID, c.Name, c.Email, c.Phone_Number
        ORDER BY c.Name
    """
    data['inactive_customers'] = execute_query(inactive_query,
                                               (last_month_start.date(), last_month_end.date(),
                                                current_month_start.date()))

    return render_template('customer_analytics.html', data=data)

@app.route('/order_management', methods=['GET', 'POST'])
def order_management():
    data = {}

    # Handle bulk operations
    if request.method == 'POST':
        if 'ship_pending' in request.form:
            query = "UPDATE CustomerOrder SET Status = 'Shipped' WHERE Status = 'Pending'"
            result = execute_query(query, fetch=False)
            if result is not None:
                flash(f"Updated {result} pending orders to 'Shipped' status.", "success")

                return redirect(url_for('order_management') )
        elif 'delete_old' in request.form:
            one_year_ago = datetime.now() - timedelta(days=365)
            query = "DELETE FROM CustomerOrder WHERE Order_Date < %s"
            result = execute_query(query, (one_year_ago.date(),), fetch=False)
            if result is not None:
                flash(f"Deleted {result} orders older than one year.", "success")
                # ADD THIS LINE - Redirect to refresh the page and show updated data
                return redirect(url_for('order_management'))

    # 1. Recent orders (last 60 days)
    sixty_days_ago = datetime.now() - timedelta(days=60)
    recent_query = """
        SELECT co.Order_ID, c.Name as Customer_Name, co.Order_Date, 
               co.Total_Price, co.Status
        FROM CustomerOrder co
        JOIN Customer c ON co.Customer_ID = c.Customer_ID
        WHERE co.Order_Date >= %s
        ORDER BY co.Order_Date DESC
    """
    data['recent_orders'] = execute_query(recent_query, (sixty_days_ago.date(),))

    # 2. Large quantity orders (>3 items)
    large_quantity_query = """
        SELECT co.Order_ID, c.Name as Customer_Name, co.Order_Date, 
               co.Total_Price, co.Status, SUM(od.Quantity) as Total_Items
        FROM CustomerOrder co
        JOIN Customer c ON co.Customer_ID = c.Customer_ID
        JOIN Order_Details od ON co.Order_ID = od.Order_ID
        GROUP BY co.Order_ID, c.Name, co.Order_Date, co.Total_Price, co.Status
        HAVING SUM(od.Quantity) > 3
        ORDER BY Total_Items DESC, co.Order_Date DESC
    """
    data['large_orders'] = execute_query(large_quantity_query)

    # 3. Highest priced orders
    highest_priced_query = """
        SELECT co.Order_ID, c.Name as Customer_Name, co.Order_Date, 
               co.Total_Price, co.Status
        FROM CustomerOrder co
        JOIN Customer c ON co.Customer_ID = c.Customer_ID
        WHERE co.Total_Price = (SELECT MAX(Total_Price) FROM CustomerOrder)
        ORDER BY co.Order_Date DESC
    """
    data['highest_orders'] = execute_query(highest_priced_query)

    # 4. Order status summary
    status_query = """
        SELECT Status, COUNT(*) as Count, SUM(Total_Price) as Total_Value
        FROM CustomerOrder 
        GROUP BY Status
        ORDER BY Count DESC
    """
    data['status_summary'] = execute_query(status_query)

    return render_template('order_management.html', data=data)

@app.route('/employees', methods=['GET', 'POST'])
def view_employees():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # Initialize variables
    sofa_table_suppliers = []
    all_suppliers = []  # Define all_suppliers here to avoid reference error

    # 1. Raise salary for managers
    if request.method == 'POST' and 'raise_managers' in request.form:
        try:
            cursor.execute("""
                UPDATE Employee 
                SET Salary = Salary * 1.10 
                WHERE position LIKE '%Manager%'
            """)
            conn.commit()
            flash('Managers received a 10% salary increase!', 'success')
        except Exception as e:
            conn.rollback()
            flash(f'Error giving raise: {e}', 'error')

    # 2. Delete unassigned employees who are not managers
    if request.method == 'POST' and 'delete_unassigned' in request.form:
        try:
            cursor.execute("""
                DELETE FROM Employee
                WHERE Branch_ID IS NULL
                AND Employee_ID NOT IN (
                    SELECT DISTINCT Manager_ID FROM Branch WHERE Manager_ID IS NOT NULL
                )
            """)
            deleted_count = cursor.rowcount
            conn.commit()
            flash(f'{deleted_count} unassigned employee(s) deleted successfully.', 'success')
        except Exception as e:
            conn.rollback()
            flash(f'Error deleting unassigned employees: {e}', 'error')

    # 3. Retrieve suppliers who supply both "Sofas" and "Tables"
    if request.method == 'POST' and 'show_sofa_table_suppliers' in request.form:
        try:
            cursor.execute("""
                SELECT DISTINCT s.Supplier_ID, s.Name AS Supplier_Name,
                       s.Contact_Number, s.Email  # ADDED CONTACT FIELDS
                FROM Supplier s
                JOIN Supplier_Product sp ON s.Supplier_ID = sp.Supplier_ID
                JOIN Product p ON sp.Product_ID = p.Product_ID
                JOIN Product_Category pc ON p.Category_ID = pc.Category_ID
                WHERE pc.Category_Name IN ('Sofa', 'Table')
                GROUP BY s.Supplier_ID, s.Name, s.Contact_Number, s.Email
                HAVING COUNT(DISTINCT pc.Category_Name) = 2
            """)
            sofa_table_suppliers = cursor.fetchall()
            flash('Suppliers of both Sofas and Tables retrieved!', 'success')
        except Exception as e:
            sofa_table_suppliers = []
            flash(f'Error retrieving suppliers: {e}', 'error')
    try:
        # Get all employees
        cursor.execute("SELECT * FROM Employee")
        employees = cursor.fetchall()

        # Ensure all salaries are floats
        for emp in employees:
            emp['Salary'] = float(emp['Salary'])

        # Calculate average salary
        total_salary = sum(emp['Salary'] for emp in employees)
        average_salary = total_salary / len(employees) if employees else 0

        # Get employees above average salary
        above_average_employees = [emp for emp in employees if emp['Salary'] > average_salary]
        above_average_count = len(above_average_employees)

        # Get manager count
        cursor.execute("SELECT COUNT(DISTINCT Manager_ID) AS count FROM Branch WHERE Manager_ID IS NOT NULL")
        managers_count = cursor.fetchone()['count']

        # Get branch count
        cursor.execute("SELECT COUNT(*) AS count FROM Branch")
        branches_count = cursor.fetchone()['count']

        # Get branch managers
        cursor.execute("""
            SELECT e.Name AS Manager_Name, b.Branch_ID 
            FROM Branch b
            JOIN Employee e ON b.Manager_ID = e.Employee_ID
            ORDER BY b.Branch_ID
        """)
        branch_managers = cursor.fetchall()

        # Get all suppliers (ADDED THIS QUERY)
        cursor.execute("""
                   SELECT Supplier_ID, Name AS Supplier_Name,
                          Contact_Number, Email  # SELECT CONTACT FIELDS
                   FROM Supplier
               """)
        all_suppliers = cursor.fetchall()

        cursor.close()
        conn.close()

        return render_template('employees.html',
                               employees=employees,
                               managers_count=managers_count,
                               branches_count=branches_count,
                               branch_managers=branch_managers,
                               average_salary=average_salary,
                               above_average_count=above_average_count,
                               above_average_employees=above_average_employees,
                               sofa_table_suppliers=sofa_table_suppliers,
                               all_suppliers=all_suppliers,
                               current_year=datetime.datetime.now().year)

    except Exception as e:
        # FIXED INDENTATION HERE
        print(f"Error occurred: {e}")
        flash(f"An error occurred: {e}", "error")
        if cursor:
            cursor.close()
        if conn:
            conn.close()
        return render_template('employees.html',
                               employees=[],
                               managers_count=0,
                               branches_count=0,
                               branch_managers=[],
                               average_salary=0,
                               above_average_count=0,
                               above_average_employees=[],
                               sofa_table_suppliers=[],
                               all_suppliers=[],
                               current_year=datetime.datetime.now().year)
@app.route('/update_employee/<int:id>', methods=['GET', 'POST'])
def update_employee(id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        if request.method == 'POST':
            # Get form data
            name = request.form['name']
            position = request.form['position']
            salary = request.form['salary']
            phone_number = request.form['phone_number']
            branch_id = request.form['branch_id']

            # Debugging: Print the form values
            print(f"Name: {name}, Position: {position}, Salary: {salary}, Phone: {phone_number}, Branch ID: {branch_id}")

            # Update the employee details in the database
            cursor.execute("""
                UPDATE Employee
                SET Name = %s, Position = %s, Salary = %s, Phone_Number = %s, Branch_ID = %s
                WHERE Employee_ID = %s
            """, (name, position, salary, phone_number, branch_id, id))

            conn.commit()
            flash("Employee updated successfully!", "success")
            cursor.close()
            conn.close()
            return redirect(url_for('view_employees'))  # Redirect to the employee list page

        # If the method is GET, fetch the employee details and display them in the form
        cursor.execute("SELECT * FROM Employee WHERE Employee_ID = %s", (id,))
        employee = cursor.fetchone()

        if not employee:
            flash("Employee not found!", "error")
            return redirect(url_for('view_employees'))  # Redirect back to employee list if employee doesn't exist

        return render_template('update_employee.html', employee=employee)

    except Exception as e:
        conn.rollback()  # Rollback in case of an error
        flash(f"An error occurred: {e}", "error")  # Show error message
        return redirect(url_for('view_employees'))  # Redirect back to employee list if something goes wrong

    finally:
        cursor.close()
        conn.close()

@app.route('/delete_employee/<int:id>', methods=['GET', 'POST'])
def delete_employee(id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        if request.method == 'POST':
            # Delete related record in user_login first
            cursor.execute("DELETE FROM user_login WHERE Employee_ID = %s", (id,))
            conn.commit()

            # Now, delete the employee
            cursor.execute("DELETE FROM Employee WHERE Employee_ID = %s", (id,))
            conn.commit()

            flash("Employee deleted successfully!", "success")
            return redirect(url_for('view_employees'))  # Redirect to the employee list page

        # If GET request, show the confirmation page
        cursor.execute("SELECT * FROM Employee WHERE Employee_ID = %s", (id,))
        employee = cursor.fetchone()

        if not employee:
            flash("Employee not found!", "error")
            return redirect(url_for('view_employees'))  # Redirect back to employee list

        return render_template('delete_employee.html', employee=employee)

    except Exception as e:
        conn.rollback()  # Rollback any changes if there is an error
        flash(f"An error occurred: {e}", "error")  # Show the error message
        return redirect(url_for('view_employees'))  # Redirect back to employee list

    finally:
        cursor.close()
        conn.close()

@app.route('/add_employee', methods=['GET', 'POST'])
def add_employee():
    if request.method == 'POST':
        conn = None
        cursor = None
        try:
            # Extract and sanitize data
            name = request.form['name'].strip()
            position = request.form['position'].strip()
            salary = request.form['salary'].strip()
            phone_number = request.form['phone_number'].replace('-', '')  # Remove dashes
            branch_id = request.form['branch_id'].strip()

            # Server-side validation
            errors = []
            if not name or len(name) < 3:
                errors.append("Name must be at least 3 characters")
            if not position:
                errors.append("Position is required")
            if not salary:
                errors.append("Salary is required")
            if not phone_number or not re.match(r'^\d{10}$', phone_number):
                errors.append("Phone number must be 10 digits (123-456-7890 format)")
            if not branch_id:
                errors.append("Branch ID is required")

            if errors:
                for error in errors:
                    flash(error, "error")
                return render_template('add_employee.html')

            # Convert numeric fields
            try:
                salary_val = float(salary)
                branch_id_val = int(branch_id)
            except ValueError:
                flash("Invalid number format", "error")
                return render_template('add_employee.html')

            # Connect to DB
            conn = get_db_connection()
            cursor = conn.cursor()

            # Verify branch exists
            cursor.execute("SELECT 1 FROM Branch WHERE Branch_ID = %s", (branch_id_val,))
            if not cursor.fetchone():
                flash("Invalid Branch ID", "error")
                return render_template('add_employee.html')

            # Generate new Employee_ID
            cursor.execute("SELECT MAX(Employee_ID) FROM Employee")
            max_id = cursor.fetchone()[0]
            new_employee_id = (max_id or 0) + 1

            # Insert employee
            cursor.execute("""
                INSERT INTO Employee (
                    Employee_ID, 
                    Name, 
                    Position, 
                    Salary, 
                    Phone_Number, 
                    Branch_ID, 
                    Hire_Date
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (
                new_employee_id,
                name,
                position,
                salary_val,
                phone_number,
                branch_id_val,
                datetime.date.today()
            ))

            conn.commit()
            flash(f"Employee added successfully! ID: {new_employee_id}", "success")
            return redirect(url_for('view_employees'))

        except Exception as e:
            if conn:
                conn.rollback()
            # Handle duplicate phone number constraint
            if "phone_number" in str(e).lower() and "duplicate" in str(e).lower():
                flash("Phone number already exists in system", "error")
            else:
                flash(f"Error adding employee: {str(e)}", "error")
            return render_template('add_employee.html')

        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    return render_template('add_employee.html')
############################3branches##################################

@app.route('/branches', methods=['GET'])
def view_branches():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        # Query to get all branches with manager names
        query_all = """
        SELECT 
            b.Branch_ID, 
            b.Location, 
            b.Manager_ID,
            b.Contact_Number, 
            b.Address,
            e.Name AS Manager_Name
        FROM Branch b
        LEFT JOIN Employee e ON b.Manager_ID = e.Employee_ID
        ORDER BY b.Branch_ID
        """

        cursor.execute(query_all)
        branches = cursor.fetchall()

        # Query to get branches with more than 10 employees
        query_busy = """
        SELECT 
            b.Branch_ID, 
            b.Location, 
            COUNT(emp.Employee_ID) AS Employee_Count
        FROM Branch b
        LEFT JOIN Employee emp ON b.Branch_ID = emp.Branch_ID
        GROUP BY b.Branch_ID, b.Location
        HAVING COUNT(emp.Employee_ID) > 10
        ORDER BY b.Branch_ID
        """

        cursor.execute(query_busy)
        busy_branches = cursor.fetchall()

        # New: Query to get staff for all branches
        query_staff = """
        SELECT 
            e.Branch_ID,
            e.Name,
            e.Position,
            e.Salary
        FROM Employee e
        ORDER BY e.Branch_ID, e.Name
        """
        cursor.execute(query_staff)
        staff = cursor.fetchall()

        # Group staff by branch_id
        branch_staff = {}
        for employee in staff:
            branch_id = employee['Branch_ID']
            if branch_id not in branch_staff:
                branch_staff[branch_id] = []
            branch_staff[branch_id].append(employee)

        if not branches:
            flash("No branches found.", "info")
        query_revenue = """
        SELECT 
            b.Branch_ID,
            b.Location,
            COALESCE(SUM(co.Total_Price), 0) AS Total_Revenue
        FROM Branch b
        LEFT JOIN CustomerOrder co ON b.Branch_ID = co.Branch_ID
        GROUP BY b.Branch_ID, b.Location
        ORDER BY b.Branch_ID
        """
        cursor.execute(query_revenue)
        branch_revenue = cursor.fetchall()

        return render_template('branches.html',
                               branches=branches,
                               busy_branches=busy_branches,
                               branch_staff=branch_staff,
                               branch_revenue=branch_revenue)


    except Exception as e:
        app.logger.error(f"Error retrieving branches: {str(e)}\n{traceback.format_exc()}")
        flash(f"An error occurred while retrieving branches: {str(e)}", "error")
        return render_template('branches.html', branches=[], busy_branches=[], branch_staff={})

    finally:
        cursor.close()
        conn.close()
@app.route('/delete_branch/<int:id>', methods=['POST'])
def delete_branch(id):
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        # First, delete related records in Warehouse
        cursor.execute("UPDATE Warehouse SET Branch_ID = NULL WHERE Branch_ID = %s", (id,))

        # Then, delete related records in Employee
        cursor.execute("UPDATE Employee SET Branch_ID = NULL WHERE Branch_ID = %s", (id,))

        # Finally, delete the branch itself
        cursor.execute("DELETE FROM Branch WHERE Branch_ID = %s", (id,))

        conn.commit()
        flash("Branch and associated records deleted successfully!", "success")

    except Exception as e:
        conn.rollback()
        app.logger.error(f"Error deleting branch: {str(e)}\n{traceback.format_exc()}")
        flash(f"An error occurred while deleting the branch: {str(e)}", "error")

    finally:
        cursor.close()
        conn.close()

    return redirect(url_for('view_branches'))

@app.route('/add_branch', methods=['GET', 'POST'])
def add_branch():
    if request.method == 'POST':
        location = request.form['location']
        manager_id = request.form['manager_id']
        contact_number = request.form['contact_number']
        address = request.form['address']

        conn = get_db_connection()
        cursor = conn.cursor()

        try:
            # Validate manager exists
            cursor.execute("SELECT Employee_ID FROM Employee WHERE Employee_ID = %s", (manager_id,))
            if not cursor.fetchone():
                flash(f"Manager ID {manager_id} does not exist in the Employee table.", "error")
                return render_template('add_branch.html')

            # Insert the new branch
            cursor.execute("""
                INSERT INTO Branch (Location, Manager_ID, Contact_Number, Address)
                VALUES (%s, %s, %s, %s)
            """, (location, manager_id, contact_number, address))

            conn.commit()
            flash("Branch added successfully!", "success")
            return redirect(url_for('view_branches'))

        except Exception as e:
            conn.rollback()
            app.logger.error(f"Error adding branch: {str(e)}\n{traceback.format_exc()}")
            flash(f"An error occurred: {str(e)}", "error")
            return render_template('add_branch.html')

        finally:
            cursor.close()
            conn.close()

    return render_template('add_branch.html')

@app.route('/update_branch/<int:id>', methods=['GET', 'POST'])
def update_branch(id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if request.method == 'POST':
        location = request.form['location']
        manager_id = request.form['manager_id']
        contact_number = request.form['contact_number']
        address = request.form['address']

        try:
            # Validate manager exists
            cursor.execute("SELECT Employee_ID FROM Employee WHERE Employee_ID = %s", (manager_id,))
            if not cursor.fetchone():
                flash(f"Manager ID {manager_id} does not exist in the Employee table.", "error")
                return redirect(url_for('update_branch', id=id))

            # Update the branch
            cursor.execute("""
                UPDATE Branch 
                SET Location = %s, Manager_ID = %s, Contact_Number = %s, Address = %s
                WHERE Branch_ID = %s
            """, (location, manager_id, contact_number, address, id))

            conn.commit()
            flash("Branch updated successfully!", "success")
            return redirect(url_for('view_branches'))

        except Exception as e:
            conn.rollback()
            app.logger.error(f"Error updating branch: {str(e)}\n{traceback.format_exc()}")
            flash(f"An error occurred: {str(e)}", "error")
            return redirect(url_for('update_branch', id=id))

        finally:
            cursor.close()
            conn.close()
    else:
        try:
            cursor.execute("SELECT * FROM Branch WHERE Branch_ID = %s", (id,))
            branch = cursor.fetchone()

            if not branch:
                flash("Branch not found", "error")
                return redirect(url_for('view_branches'))

            return render_template('update_branch.html', branch=branch)

        except Exception as e:
            app.logger.error(f"Error retrieving branch: {str(e)}\n{traceback.format_exc()}")
            flash(f"An error occurred: {str(e)}", "error")
            return redirect(url_for('view_branches'))

        finally:
            cursor.close()
            conn.close()
##############################delivery###########################
@app.route('/deliveries', methods=['GET'])
def view_deliveries():
    conn = get_db_connection()
    if not conn:
        return render_template('deliveries.html', deliveries=[], page=1, total_pages=1, driver_stats=[], max_deliveries=0)

    cursor = conn.cursor(dictionary=True)

    try:
        page = request.args.get('page', 1, type=int)
        status_filter = request.args.get('status', None)
        per_page = 10
        offset = (page - 1) * per_page

        # Query for deliveries list (unchanged)
        base_query = """
            SELECT d.*, o.Order_Date, o.Total_Price, c.Name AS Customer_Name
            FROM Delivery d
            JOIN CustomerOrder o ON d.Order_ID = o.Order_ID
            JOIN Customer c ON o.Customer_ID = c.Customer_ID
        """

        where_clause = ""
        query_params = ()
        count_params = ()

        if status_filter:
            where_clause = " WHERE d.Delivery_Status = %s"
            query_params = (status_filter,)
            count_params = (status_filter,)

        data_query = base_query + where_clause + " ORDER BY d.Delivery_ID LIMIT %s OFFSET %s"
        cursor.execute(data_query, query_params + (per_page, offset))
        deliveries = cursor.fetchall()

        count_query = "SELECT COUNT(*) AS count FROM Delivery d" + where_clause
        cursor.execute(count_query, count_params)
        total_deliveries = cursor.fetchone()['count']
        total_pages = (total_deliveries + per_page - 1) // per_page

        # CORRECTED: Driver delivery statistics using Driver table
        # Updated driver statistics query
        driver_query = """
        SELECT 
            dr.Driver_ID,
            dr.Driver_Name,
            COUNT(del.Delivery_ID) AS total,
            SUM(CASE WHEN del.Delivery_Status = 'Delivered' THEN 1 ELSE 0 END) AS completed,
            SUM(CASE WHEN del.Delivery_Status = 'In Transit' THEN 1 ELSE 0 END) AS in_transit,
            SUM(CASE WHEN del.Delivery_Status = 'Shipped' THEN 1 ELSE 0 END) AS shipped,
            SUM(CASE WHEN del.Delivery_Status = 'Scheduled' THEN 1 ELSE 0 END) AS scheduled,
            SUM(CASE WHEN del.Delivery_Status = 'Pending' THEN 1 ELSE 0 END) AS pending
        FROM Driver dr
        LEFT JOIN Delivery del ON dr.Driver_ID = del.Driver_ID
        GROUP BY dr.Driver_ID
        ORDER BY total DESC
        """
        cursor.execute(driver_query)
        driver_stats = cursor.fetchall()

        # Calculate max deliveries for visualization (if needed)
        max_deliveries = max([driver['total'] for driver in driver_stats]) if driver_stats else 0

        return render_template('deliveries.html',
                               deliveries=deliveries,
                               page=page,
                               total_pages=total_pages,
                               current_status=status_filter,
                               driver_stats=driver_stats,
                               max_deliveries=max_deliveries)

    except Error as e:
        flash(f"Error fetching data: {str(e)}", "error")
        return render_template('deliveries.html', deliveries=[], page=1, total_pages=1, driver_stats=[], max_deliveries=0)

    finally:
        if conn.is_connected():
            cursor.close()
            conn.close()



@app.route('/update_delivery/<int:id>', methods=['GET', 'POST'])
def update_delivery(id):
    conn = get_db_connection()
    if not conn:
        return redirect(url_for('view_deliveries'))

    cursor = conn.cursor(dictionary=True)

    try:
        if request.method == 'POST':
            delivery_status = request.form['delivery_status']
            estimated_date = request.form['estimated_delivery_date']
            actual_date = request.form.get('actual_delivery_date')
            tracking_number = request.form['tracking_number']
            driver_id = request.form.get('driver_id') or None

            # Update delivery
            cursor.execute("""
                UPDATE Delivery
                SET Delivery_Status = %s, 
                    Estimated_Delivery_Date = %s, 
                    Actual_Delivery_Date = %s, 
                    Tracking_Number = %s,
                    Driver_ID = %s
                WHERE Delivery_ID = %s
            """, (delivery_status, estimated_date, actual_date, tracking_number, driver_id, id))

            conn.commit()
            flash("Delivery updated successfully!", "success")
            return redirect(url_for('view_deliveries'))

        # Fetch delivery details
        cursor.execute("SELECT * FROM Delivery WHERE Delivery_ID = %s", (id,))
        delivery = cursor.fetchone()

        if not delivery:
            flash("Delivery not found!", "error")
            return redirect(url_for('view_deliveries'))

        # Fetch employees for driver dropdown
        cursor.execute("SELECT Employee_ID, Name FROM Employee")
        employees = cursor.fetchall()

        return render_template('update_delivery.html', delivery=delivery, employees=employees)

    except Exception as e:
        conn.rollback()
        flash(f"An error occurred: {e}", "error")
        return redirect(url_for('view_deliveries'))

    finally:
        if conn.is_connected():
            cursor.close()
            conn.close()


@app.route('/delete_delivery/<int:id>', methods=['GET', 'POST'])
def delete_delivery(id):
    conn = get_db_connection()
    if not conn:
        return redirect(url_for('view_deliveries'))

    cursor = conn.cursor(dictionary=True)

    try:
        if request.method == 'POST':
            cursor.execute("DELETE FROM Delivery WHERE Delivery_ID = %s", (id,))
            conn.commit()
            flash("Delivery deleted successfully!", "success")
            return redirect(url_for('view_deliveries'))

        cursor.execute("""
            SELECT d.*, o.Order_Date, c.Name AS Customer_Name
            FROM Delivery d
            JOIN CustomerOrder o ON d.Order_ID = o.Order_ID
            JOIN Customer c ON o.Customer_ID = c.Customer_ID
            WHERE d.Delivery_ID = %s
        """, (id,))
        delivery = cursor.fetchone()

        if not delivery:
            flash("Delivery not found!", "error")
            return redirect(url_for('view_deliveries'))

        return render_template('delete_delivery.html', delivery=delivery)

    except Exception as e:
        conn.rollback()
        flash(f"An error occurred: {e}", "error")
        return redirect(url_for('view_deliveries'))

    finally:
        if conn.is_connected():
            cursor.close()
            conn.close()


@app.route('/view_orders', methods=['GET'])
def view_orders():
    conn = get_db_connection()
    if not conn:
        return redirect(url_for('dashboard'))

    cursor = conn.cursor(dictionary=True)

    try:
        # Fetch orders without deliveries
        cursor.execute("""
            SELECT o.*, c.Name AS Customer_Name
            FROM CustomerOrder o
            JOIN Customer c ON o.Customer_ID = c.Customer_ID
            LEFT JOIN Delivery d ON o.Order_ID = d.Order_ID
            WHERE d.Order_ID IS NULL
        """)
        orders = cursor.fetchall()

        return render_template('orders.html', orders=orders)

    except Exception as e:
        flash(f"An error occurred: {e}", "error")
        return redirect(url_for('dashboard'))

    finally:
        if conn.is_connected():
            cursor.close()
            conn.close()


@app.route('/create_delivery', methods=['GET', 'POST'])
def create_delivery():
    conn = get_db_connection()
    if not conn:
        return redirect(url_for('view_deliveries'))

    cursor = conn.cursor(dictionary=True)

    if request.method == 'POST':
        try:
            # Extract form data
            order_id = request.form['order_id']
            delivery_status = request.form['delivery_status']
            estimated_date = request.form['estimated_delivery_date']
            actual_date = request.form.get('actual_delivery_date')
            tracking_number = request.form['tracking_number']
            driver_id = request.form.get('driver_id') or None  # Convert empty to NULL

            # Validate driver exists if provided
            if driver_id:
                cursor.execute("SELECT 1 FROM Driver WHERE Driver_ID = %s", (driver_id,))
                if not cursor.fetchone():
                    flash("Invalid driver selected. Please choose a valid driver.", "error")
                    return redirect(url_for('create_delivery'))

            # Get next delivery ID
            cursor.execute("SELECT MAX(Delivery_ID) AS max_id FROM Delivery")
            max_id = cursor.fetchone()['max_id']
            next_id = max_id + 1 if max_id else 1

            # Create new delivery
            cursor.execute("""
                INSERT INTO Delivery (
                    Delivery_ID, Order_ID, Delivery_Status, 
                    Estimated_Delivery_Date, Actual_Delivery_Date, 
                    Tracking_Number, Driver_ID
                ) VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (
                next_id, order_id, delivery_status,
                estimated_date, actual_date,
                tracking_number, driver_id
            ))

            conn.commit()
            flash("Delivery created successfully!", "success")
            return redirect(url_for('view_deliveries'))


        except Exception as e:
            conn.rollback()
            flash(f"Unexpected error: {str(e)}", "error")
            return redirect(url_for('create_delivery'))

        finally:
            if conn.is_connected():
                cursor.close()
                conn.close()

    else:  # GET request
        try:
            # Fetch orders without deliveries
            cursor.execute("""
                SELECT o.Order_ID, o.Order_Date, c.Name AS Customer_Name
                FROM CustomerOrder o
                JOIN Customer c ON o.Customer_ID = c.Customer_ID
                LEFT JOIN Delivery d ON o.Order_ID = d.Order_ID
                WHERE d.Order_ID IS NULL
            """)
            orders = cursor.fetchall()

            # CORRECTED: Fetch drivers from Driver table
            cursor.execute("SELECT Driver_ID, Driver_Name FROM Driver")
            drivers = cursor.fetchall()  # Renamed for clarity

            return render_template('create_delivery.html',
                                   orders=orders,
                                   drivers=drivers)  # Pass drivers to template

        except Exception as e:
            flash(f"Error loading form: {str(e)}", "error")
            return redirect(url_for('view_deliveries'))

        finally:
            if conn.is_connected():
                cursor.close()
                conn.close()
@app.route('/completed_deliveries', methods=['GET'])
def completed_deliveries():
    conn = get_db_connection()
    if not conn:
        return render_template('completed_deliveries.html', deliveries=[])

    cursor = conn.cursor(dictionary=True)

    try:
        # Query to get completed deliveries with order and customer details
        query = """
        SELECT 
            d.Delivery_ID,
            d.Delivery_Status,
            d.Estimated_Delivery_Date,
            d.Actual_Delivery_Date,
            d.Tracking_Number,
            o.Order_ID,
            o.Order_Date,
            o.Total_Price,
            c.Customer_ID,
            c.Name AS Customer_Name,
            c.Email AS Customer_Email,
            e.Name AS Driver_Name
        FROM Delivery d
        JOIN CustomerOrder o ON d.Order_ID = o.Order_ID
        JOIN Customer c ON o.Customer_ID = c.Customer_ID
        LEFT JOIN Employee e ON d.Driver_ID = e.Employee_ID
        WHERE d.Delivery_Status = 'Delivered'
        ORDER BY d.Actual_Delivery_Date DESC
        """

        cursor.execute(query)
        deliveries = cursor.fetchall()

        return render_template('completed_deliveries.html', deliveries=deliveries)

    except Exception as e:
        flash(f"Error retrieving completed deliveries: {str(e)}", "error")
        return render_template('completed_deliveries.html', deliveries=[])

    finally:
        if conn.is_connected():
            cursor.close()
            conn.close()






# Remove the old individual routes and replace the menu routes:
@app.route('/products')
def products_menu():
    return redirect(url_for('product_analytics'))


@app.route('/orders')
def orders_menu():
    return redirect(url_for('order_management'))





if __name__ == '__main__':
    app.run(debug=True)