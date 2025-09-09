from flask import (
    Blueprint, flash, g, redirect, render_template, request, url_for, jsonify
)
from werkzeug.exceptions import abort
from flaskr.auth import login_required
from flaskr.db import get_db

bp = Blueprint('cart', __name__, url_prefix='/cart')

@bp.route('/')
@login_required
def view_cart():
    db = get_db()
    cart_items = db.execute(
        'SELECT ci.id, ci.quantity, p.name, p.price, p.image_url, p.stock, '
        'p.id as product_id, (p.price * ci.quantity) as subtotal '
        'FROM cart_item ci JOIN product p ON ci.product_id = p.id '
        'WHERE ci.user_id = ?',
        (g.user['id'],)
    ).fetchall()
    
    total = sum(item['subtotal'] for item in cart_items)
    
    return render_template('cart/index.html', cart_items=cart_items, total=total)

@bp.route('/add', methods=['POST'])
@login_required
def add_to_cart():
    product_id = request.form.get('product_id', type=int)
    quantity = request.form.get('quantity', type=int, default=1)
    
    if not product_id or quantity < 1:
        flash('Invalid request')
        return redirect(url_for('products.index'))
    
    db = get_db()
    
    # Check if product exists and has enough stock
    product = db.execute(
        'SELECT * FROM product WHERE id = ?', (product_id,)
    ).fetchone()
    
    if not product or product['stock'] < quantity:
        flash('Product not available in requested quantity')
        return redirect(url_for('products.index'))
    
    # Check if product is already in cart
    existing_item = db.execute(
        'SELECT * FROM cart_item WHERE user_id = ? AND product_id = ?',
        (g.user['id'], product_id)
    ).fetchone()
    
    if existing_item:
        new_quantity = existing_item['quantity'] + quantity
        if new_quantity > product['stock']:
            flash('Cannot add more of this item')
            return redirect(url_for('cart.view_cart'))
            
        db.execute(
            'UPDATE cart_item SET quantity = ? WHERE id = ?',
            (new_quantity, existing_item['id'])
        )
    else:
        db.execute(
            'INSERT INTO cart_item (user_id, product_id, quantity)'
            ' VALUES (?, ?, ?)',
            (g.user['id'], product_id, quantity)
        )
    
    db.commit()
    flash('Item added to cart')
    return redirect(url_for('cart.view_cart'))

@bp.route('/<int:id>/update', methods=['POST'])
@login_required
def update_quantity(id):
    quantity = request.form.get('quantity', type=int)
    
    if not quantity or quantity < 0:
        flash('Invalid quantity')
        return redirect(url_for('cart.view_cart'))
    
    db = get_db()
    cart_item = db.execute(
        'SELECT ci.*, p.stock FROM cart_item ci '
        'JOIN product p ON ci.product_id = p.id '
        'WHERE ci.id = ? AND ci.user_id = ?',
        (id, g.user['id'])
    ).fetchone()
    
    if not cart_item:
        abort(404)
    
    if quantity > cart_item['stock']:
        flash('Not enough stock available')
        return redirect(url_for('cart.view_cart'))
    
    if quantity == 0:
        db.execute('DELETE FROM cart_item WHERE id = ?', (id,))
    else:
        db.execute(
            'UPDATE cart_item SET quantity = ? WHERE id = ?',
            (quantity, id)
        )
    
    db.commit()
    return redirect(url_for('cart.view_cart'))

@bp.route('/<int:id>/delete', methods=['POST'])
@login_required
def delete_item(id):
    db = get_db()
    db.execute(
        'DELETE FROM cart_item WHERE id = ? AND user_id = ?',
        (id, g.user['id'])
    )
    db.commit()
    flash('Item removed from cart')
    return redirect(url_for('cart.view_cart'))

@bp.route('/clear', methods=['POST'])
@login_required
def clear_cart():
    db = get_db()
    db.execute('DELETE FROM cart_item WHERE user_id = ?', (g.user['id'],))
    db.commit()
    flash('Cart cleared')
    return redirect(url_for('cart.view_cart')) 