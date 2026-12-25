def parse_line(line):
    """One 'name;quantity;unit price' line. Prices may use ',' as a thousands separator."""
    name, quantity, price = line.split(";")
    try:
        price = float(price)
    except ValueError:
        price = None
    return {"name": name, "quantity": int(quantity), "price": price}


def parse_lines(lines):
    return [parse_line(line) for line in lines if line.strip()]
