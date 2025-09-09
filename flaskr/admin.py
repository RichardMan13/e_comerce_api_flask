from flask import (
    Blueprint, flash, g, redirect, render_template, request, url_for, jsonify
)
from werkzeug.exceptions import abort
from flaskr.auth import login_required
from flaskr.db import get_db

bp = Blueprint('admin', __name__, url_prefix='/admin')

@bp.route('/dashboard')
@login_required
def dashboard():
    db = get_db()
    
    # Get statistics
    stats = {
        'total_users': db.execute('SELECT COUNT(*) as count FROM user').fetchone()['count'],
        'total_products': db.execute('SELECT COUNT(*) as count FROM product').fetchone()['count'],
        'total_orders': db.execute('SELECT COUNT(*) as count FROM orders').fetchone()['count'],
        'total_revenue': db.execute('SELECT SUM(amount) as sum FROM payment WHERE status = ?', 
                                  ('completed',)).fetchone()['sum'] or 0,
        'pending_orders': db.execute('SELECT COUNT(*) as count FROM orders WHERE status = ?',
                                   ('pending',)).fetchone()['count'],
    }
    
    # Get recent orders
    recent_orders = db.execute(
        'SELECT o.*, u.username FROM orders o '
        'JOIN user u ON o.user_id = u.id '
        'ORDER BY o.created_at DESC LIMIT 5'
    ).fetchall()
    
    # Get low stock products (less than 5 items)
    low_stock = db.execute(
        'SELECT * FROM product WHERE stock < 5'
    ).fetchall()
    
    return render_template('admin/dashboard.html', stats=stats, 
                         recent_orders=recent_orders, low_stock=low_stock)

@bp.route('/users')
@login_required
def list_users():
    db = get_db()
    users = db.execute(
        'SELECT u.*, '
        '(SELECT COUNT(*) FROM orders WHERE user_id = u.id) as order_count '
        'FROM user u ORDER BY u.created_at DESC'
    ).fetchall()
    return render_template('admin/users.html', users=users)

@bp.route('/users/<int:id>')
@login_required
def user_details(id):
    user = get_db().execute(
        'SELECT * FROM user WHERE id = ?', (id,)
    ).fetchone()
    
    if user is None:
        abort(404, f"User id {id} doesn't exist.")
    
    orders = get_db().execute(
        'SELECT * FROM orders WHERE user_id = ? ORDER BY created_at DESC',
        (id,)
    ).fetchall()
    
    return render_template('admin/user_details.html', user=user, orders=orders)

@bp.route('/users/<int:id>/toggle-admin', methods=['POST'])
@login_required
def toggle_admin(id):
    db = get_db()
    user = db.execute('SELECT * FROM user WHERE id = ?', (id,)).fetchone()
    
    if user is None:
        abort(404, f"User id {id} doesn't exist.")
    
    # Prevent self-demotion
    if user['id'] == g.user['id']:
        flash("You cannot change your own admin status")
        return redirect(url_for('admin.list_users'))
    
    db.execute(
        'UPDATE user SET is_admin = ? WHERE id = ?',
        (not user['is_admin'], id)
    )
    db.commit()
    
    flash(f"Admin status updated for {user['username']}")
    return redirect(url_for('admin.list_users')) 