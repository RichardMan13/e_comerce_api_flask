from flask import (
    Blueprint, flash, g, redirect, render_template, request, url_for, jsonify
)
from werkzeug.exceptions import abort
from flaskr.auth import login_required
from flaskr.db import get_db

bp = Blueprint('payments', __name__, url_prefix='/payments')

@bp.route('/process/<int:order_id>', methods=['GET', 'POST'])
@login_required
def process(order_id):
    db = get_db()
    order = db.execute(
        'SELECT o.*, u.username FROM orders o JOIN user u ON o.user_id = u.id '
        'WHERE o.id = ? AND o.user_id = ? AND o.status = ?',
        (order_id, g.user['id'], 'pending')
    ).fetchone()
    
    if order is None:
        abort(404, "Order not found or already processed")
    
    if request.method == 'POST':
        payment_method = request.form.get('payment_method')
        if not payment_method:
            flash('Payment method is required')
            return redirect(url_for('payments.process', order_id=order_id))
        
        try:
            # In a real application, you would integrate with a payment gateway here
            # For this example, we'll just mark the payment as successful
            
            db.execute(
                'INSERT INTO payment (order_id, amount, status, payment_method) '
                'VALUES (?, ?, ?, ?)',
                (order_id, order['total_amount'], 'completed', payment_method)
            )
            
            db.execute(
                'UPDATE orders SET status = ? WHERE id = ?',
                ('completed', order_id)
            )
            
            db.commit()
            flash('Payment processed successfully')
            return redirect(url_for('orders.get_order', id=order_id))
            
        except Exception as e:
            db.rollback()
            flash('An error occurred while processing the payment')
            return redirect(url_for('payments.process', order_id=order_id))
    
    return render_template('payments/process.html', order=order)

@bp.route('/history')
@login_required
def history():
    db = get_db()
    payments = db.execute(
        'SELECT p.*, o.id as order_id FROM payment p '
        'JOIN orders o ON p.order_id = o.id '
        'WHERE o.user_id = ? ORDER BY p.created_at DESC',
        (g.user['id'],)
    ).fetchall()
    return render_template('payments/history.html', payments=payments) 