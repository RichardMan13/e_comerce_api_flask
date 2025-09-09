from flask import (
    Blueprint, flash, g, redirect, render_template, request, url_for, jsonify
)
from werkzeug.exceptions import abort
from flaskr.auth import login_required
from flaskr.db import get_db

bp = Blueprint('orders', __name__, url_prefix='/orders')

@bp.route('/')
@login_required
def index():
    db = get_db()
    orders = db.execute(
        'SELECT o.id, o.created_at, o.status, o.total_amount, '
        '(SELECT COUNT(*) FROM order_item oi WHERE oi.order_id = o.id) as item_count '
        'FROM orders o WHERE o.user_id = ? ORDER BY o.created_at DESC',
        (g.user['id'],)
    ).fetchall()
    return render_template('orders/index.html', orders=orders)

@bp.route('/<int:id>')
@login_required
def get_order(id):
    order = get_db().execute(
        'SELECT o.*, u.username FROM orders o JOIN user u ON o.user_id = u.id '
        'WHERE o.id = ? AND o.user_id = ?',
        (id, g.user['id'])
    ).fetchone()
    
    if order is None:
        abort(404, f"Order id {id} doesn't exist.")
        
    items = get_db().execute(
        'SELECT oi.*, p.name, p.image_url FROM order_item oi '
        'JOIN product p ON oi.product_id = p.id '
        'WHERE oi.order_id = ?',
        (id,)
    ).fetchall()
    
    return render_template('orders/detail.html', order=order, items=items)

@bp.route('/create', methods=['POST'])
@login_required
def create():
    db = get_db()
    
    # Get cart items
    cart_items = db.execute(
        'SELECT ci.quantity, p.id as product_id, p.price, p.stock '
        'FROM cart_item ci JOIN product p ON ci.product_id = p.id '
        'WHERE ci.user_id = ?',
        (g.user['id'],)
    ).fetchall()
    
    if not cart_items:
        flash('Your cart is empty')
        return redirect(url_for('cart.view_cart'))
    
    # Check stock availability
    for item in cart_items:
        if item['quantity'] > item['stock']:
            flash(f'Some items are no longer available in the requested quantity')
            return redirect(url_for('cart.view_cart'))
    
    # Calculate total
    total_amount = sum(item['price'] * item['quantity'] for item in cart_items)
    
    try:
        # Create order
        db.execute(
            'INSERT INTO orders (user_id, status, total_amount) VALUES (?, ?, ?)',
            (g.user['id'], 'pending', total_amount)
        )
        order_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]
        
        # Create order items and update stock
        for item in cart_items:
            db.execute(
                'INSERT INTO order_item (order_id, product_id, quantity, price) '
                'VALUES (?, ?, ?, ?)',
                (order_id, item['product_id'], item['quantity'], item['price'])
            )
            db.execute(
                'UPDATE product SET stock = stock - ? WHERE id = ?',
                (item['quantity'], item['product_id'])
            )
        
        # Clear cart
        db.execute('DELETE FROM cart_item WHERE user_id = ?', (g.user['id'],))
        
        db.commit()
        return redirect(url_for('orders.get_order', id=order_id))
        
    except Exception as e:
        db.rollback()
        flash('An error occurred while processing your order')
        return redirect(url_for('cart.view_cart'))

@bp.route('/<int:id>/cancel', methods=['POST'])
@login_required
def cancel_order(id):
    db = get_db()
    order = db.execute(
        'SELECT * FROM orders WHERE id = ? AND user_id = ? AND status = ?',
        (id, g.user['id'], 'pending')
    ).fetchone()
    
    if order is None:
        abort(404, "Order not found or cannot be cancelled")
    
    try:
        # Return items to stock
        items = db.execute(
            'SELECT * FROM order_item WHERE order_id = ?', (id,)
        ).fetchall()
        
        for item in items:
            db.execute(
                'UPDATE product SET stock = stock + ? WHERE id = ?',
                (item['quantity'], item['product_id'])
            )
        
        # Update order status
        db.execute(
            'UPDATE orders SET status = ? WHERE id = ?',
            ('cancelled', id)
        )
        
        db.commit()
        flash('Order cancelled successfully')
        
    except Exception as e:
        db.rollback()
        flash('An error occurred while cancelling the order')
    
    return redirect(url_for('orders.index')) 