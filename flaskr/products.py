from flask import (
    Blueprint, flash, g, redirect, render_template, request, url_for, jsonify
)
from werkzeug.exceptions import abort
from flaskr.auth import login_required
from flaskr.db import get_db

bp = Blueprint('products', __name__, url_prefix='/products')

@bp.route('/', methods=['GET'])
def index():
    db = get_db()
    products = db.execute(
        'SELECT p.id, p.name, p.description, p.price, p.stock, '
        'c.name as category_name, p.image_url '
        'FROM product p JOIN category c ON p.category_id = c.id '
        'ORDER BY p.created_at DESC'
    ).fetchall()
    return render_template('products/index.html', products=products)

@bp.route('/<int:id>', methods=['GET'])
def get_product(id):
    product = get_db().execute(
        'SELECT p.*, c.name as category_name, '
        'AVG(r.rating) as avg_rating, '
        'COUNT(r.id) as review_count '
        'FROM product p '
        'JOIN category c ON p.category_id = c.id '
        'LEFT JOIN review r ON p.id = r.product_id '
        'WHERE p.id = ? '
        'GROUP BY p.id',
        (id,)
    ).fetchone()
    
    if product is None:
        abort(404, f"Product id {id} doesn't exist.")
    
    reviews = get_db().execute(
        'SELECT r.*, u.username FROM review r '
        'JOIN user u ON r.user_id = u.id '
        'WHERE r.product_id = ? '
        'ORDER BY r.created_at DESC',
        (id,)
    ).fetchall()
        
    return render_template('products/detail.html', 
                         product=product, 
                         reviews=reviews)

@bp.route('/create', methods=['GET', 'POST'])
def create():
    if request.method == 'POST':
        name = request.form['name']
        description = request.form['description']
        price = request.form['price']
        stock = request.form['stock']
        category_id = request.form['category_id']
        image_url = request.form['image_url']
        error = None

        if not name:
            error = 'Name is required.'
        elif not price:
            error = 'Price is required.'

        if error is not None:
            flash(error)
        else:
            db = get_db()
            db.execute(
                'INSERT INTO product (name, description, price, stock, category_id, image_url)'
                ' VALUES (?, ?, ?, ?, ?, ?)',
                (name, description, price, stock, category_id, image_url)
            )
            db.commit()
            return redirect(url_for('products.index'))

    categories = get_db().execute('SELECT * FROM category').fetchall()
    return render_template('products/create.html', categories=categories)

@bp.route('/<int:id>/update', methods=['GET', 'POST'])
def update(id):
    product = get_db().execute(
        'SELECT * FROM product WHERE id = ?', (id,)
    ).fetchone()

    if request.method == 'POST':
        name = request.form['name']
        description = request.form['description']
        price = request.form['price']
        stock = request.form['stock']
        category_id = request.form['category_id']
        image_url = request.form['image_url']
        error = None

        if not name:
            error = 'Name is required.'
        elif not price:
            error = 'Price is required.'

        if error is not None:
            flash(error)
        else:
            db = get_db()
            db.execute(
                'UPDATE product SET name = ?, description = ?, price = ?, '
                'stock = ?, category_id = ?, image_url = ? WHERE id = ?',
                (name, description, price, stock, category_id, image_url, id)
            )
            db.commit()
            return redirect(url_for('products.index'))

    categories = get_db().execute('SELECT * FROM category').fetchall()
    return render_template('products/update.html', product=product, categories=categories)

@bp.route('/<int:id>/delete', methods=['POST'])
def delete(id):
    db = get_db()
    db.execute('DELETE FROM product WHERE id = ?', (id,))
    db.commit()
    return redirect(url_for('products.index'))

@bp.route('/search')
def search():
    query = request.args.get('q', '')
    category_id = request.args.get('category', type=int)
    min_price = request.args.get('min_price', type=float)
    max_price = request.args.get('max_price', type=float)
    
    db = get_db()
    sql = '''
        SELECT p.id, p.name, p.description, p.price, p.stock,
               c.name as category_name, p.image_url,
               AVG(r.rating) as avg_rating,
               COUNT(r.id) as review_count
        FROM product p 
        JOIN category c ON p.category_id = c.id
        LEFT JOIN review r ON p.id = r.product_id
        WHERE 1=1
    '''
    params = []
    
    if query:
        sql += ' AND (p.name LIKE ? OR p.description LIKE ?)'
        params.extend(['%' + query + '%'] * 2)
    
    if category_id:
        sql += ' AND p.category_id = ?'
        params.append(category_id)
    
    if min_price is not None:
        sql += ' AND p.price >= ?'
        params.append(min_price)
    
    if max_price is not None:
        sql += ' AND p.price <= ?'
        params.append(max_price)
    
    sql += ' GROUP BY p.id ORDER BY p.created_at DESC'
    
    products = db.execute(sql, params).fetchall()
    categories = db.execute('SELECT * FROM category').fetchall()
    
    return render_template('products/search.html', 
                         products=products, 
                         categories=categories,
                         query=query,
                         category_id=category_id,
                         min_price=min_price,
                         max_price=max_price)

@bp.route('/<int:id>/reviews', methods=['POST'])
@login_required
def add_review(id):
    rating = request.form.get('rating', type=int)
    comment = request.form.get('comment')
    
    if not rating or rating < 1 or rating > 5:
        flash('Rating must be between 1 and 5')
        return redirect(url_for('products.get_product', id=id))
    
    db = get_db()
    
    # Check if user has already reviewed this product
    existing_review = db.execute(
        'SELECT * FROM review WHERE product_id = ? AND user_id = ?',
        (id, g.user['id'])
    ).fetchone()
    
    if existing_review:
        flash('You have already reviewed this product')
        return redirect(url_for('products.get_product', id=id))
    
    db.execute(
        'INSERT INTO review (product_id, user_id, rating, comment) '
        'VALUES (?, ?, ?, ?)',
        (id, g.user['id'], rating, comment)
    )
    db.commit()
    flash('Review added successfully')
    return redirect(url_for('products.get_product', id=id)) 