import io
import os

from PIL import Image

URL = "/api/v1/modelos"


def _png(ancho: int, alto: int) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (ancho, alto), (40, 190, 110)).save(buf, format="PNG")
    return buf.getvalue()


def _subir(client, headers, modelo_id, contenido, nombre="a.png", tipo="image/png"):
    return client.post(f"{URL}/{modelo_id}/foto", headers=headers, files={"archivo": (nombre, contenido, tipo)})


def test_crear_modelo(client, admin_headers):
    r = client.post(URL, headers=admin_headers,
                    json={"marca": " Nike ", "nombre": "Cushlon  Blanco/Cremita", "precio_local": "1299.00"})
    assert r.status_code == 200, r.text
    assert r.json()["marca"] == "Nike" and r.json()["nombre"] == "Cushlon Blanco/Cremita"
    assert r.json()["precio_local"] == "1299.00" and r.json()["foto_url"] is None
    assert r.json()["activo"] is True


def test_modelo_duplicado_409(client, admin_headers, crear_modelo):
    crear_modelo(nombre="Air Force Blanco")
    datos = {"marca": "NIKE", "nombre": "air force blanco", "precio_local": "1"}
    r = client.post(URL, headers=admin_headers, json=datos)
    assert r.status_code == 409
    assert isinstance(r.json()["detail"], str)


def test_precio_cero_422(client, admin_headers):
    r = client.post(URL, headers=admin_headers, json={"marca": "Nike", "nombre": "X", "precio_local": "0"})
    assert r.status_code == 422


def test_marca_vacia_422(client, admin_headers):
    r = client.post(URL, headers=admin_headers, json={"marca": "   ", "nombre": "X", "precio_local": "10"})
    assert r.status_code == 422


def test_vendedor_no_ve_el_catalogo_completo_ni_edita(client, vendedor_headers, crear_modelo):
    """El vendedor solo ve los modelos con pares en su lugar (GET /ventas/modelos), nunca el catálogo entero."""
    m = crear_modelo()
    assert client.get(URL, headers=vendedor_headers).status_code == 403
    assert client.get(f"{URL}/{m['id']}", headers=vendedor_headers).status_code == 403
    r = client.post(URL, headers=vendedor_headers, json={"marca": "A", "nombre": "B", "precio_local": "1"})
    assert r.status_code == 403
    assert client.post(f"{URL}/{m['id']}/desactivar", headers=vendedor_headers).status_code == 403
    assert _subir(client, vendedor_headers, m["id"], _png(10, 10)).status_code == 403


def test_buscar_sin_acentos(client, admin_headers, crear_modelo):
    crear_modelo(nombre="Cushlon Blanco/Cremita")
    crear_modelo(marca="Adidas", nombre="Campus Café")
    for q in ("cremita", "CUSHLON"):
        nombres = [m["nombre"] for m in client.get(f"{URL}?q={q}", headers=admin_headers).json()]
        assert nombres == ["Cushlon Blanco/Cremita"]
    nombres = [m["nombre"] for m in client.get(f"{URL}?q=cafe", headers=admin_headers).json()]
    assert nombres == ["Campus Café"]


def test_desactivado_no_sale_en_activos(client, admin_headers, crear_modelo):
    m = crear_modelo()
    assert client.post(f"{URL}/{m['id']}/desactivar", headers=admin_headers).status_code == 200
    assert client.get(f"{URL}?activos=true", headers=admin_headers).json() == []
    todos = client.get(f"{URL}?activos=false", headers=admin_headers).json()
    assert [x["activo"] for x in todos] == [False]
    assert client.post(f"{URL}/{m['id']}/activar", headers=admin_headers).json()["activo"] is True


def test_editar_modelo(client, admin_headers, crear_modelo):
    m = crear_modelo()
    r = client.put(f"{URL}/{m['id']}", headers=admin_headers,
                   json={"marca": "Nike", "nombre": m["nombre"], "precio_local": "1499.00"})
    assert r.status_code == 200 and r.json()["precio_local"] == "1499.00"


def test_editar_a_nombre_de_otro_409(client, admin_headers, crear_modelo):
    crear_modelo(nombre="Uno")
    m2 = crear_modelo(nombre="Dos")
    datos = {"marca": "Nike", "nombre": "uno", "precio_local": "1"}
    r = client.put(f"{URL}/{m2['id']}", headers=admin_headers, json=datos)
    assert r.status_code == 409


def test_editar_inexistente_404(client, admin_headers):
    r = client.put(f"{URL}/9999", headers=admin_headers, json={"marca": "A", "nombre": "B", "precio_local": "1"})
    assert r.status_code == 404


def test_subir_foto_y_servirla(client, admin_headers, crear_modelo):
    m = crear_modelo()
    r = _subir(client, admin_headers, m["id"], _png(1600, 900))
    assert r.status_code == 200, r.text
    url = r.json()["foto_url"]
    img = client.get(url)
    assert img.status_code == 200 and img.headers["content-type"] == "image/webp"
    assert "immutable" in img.headers["cache-control"]
    assert max(Image.open(io.BytesIO(img.content)).size) == 800


def test_reemplazar_foto_borra_la_anterior(client, admin_headers, crear_modelo):
    m = crear_modelo()
    vieja = _subir(client, admin_headers, m["id"], _png(100, 100)).json()["foto_url"].rsplit("/", 1)[1]
    assert os.path.exists(os.path.join(os.environ["MEDIA_DIR"], vieja))
    nueva = _subir(client, admin_headers, m["id"], _png(120, 100)).json()["foto_url"].rsplit("/", 1)[1]
    assert nueva != vieja
    assert not os.path.exists(os.path.join(os.environ["MEDIA_DIR"], vieja))


def test_foto_no_imagen_422(client, admin_headers, crear_modelo):
    m = crear_modelo()
    r = _subir(client, admin_headers, m["id"], b"hola", nombre="a.txt", tipo="text/plain")
    assert r.status_code == 422
    assert isinstance(r.json()["detail"], str)


def test_foto_mayor_5mb_413(client, admin_headers, crear_modelo):
    m = crear_modelo()
    r = _subir(client, admin_headers, m["id"], b"0" * (5 * 1024 * 1024 + 1))
    assert r.status_code == 413
    assert r.json()["detail"] == "La foto pesa más de 5 MB"


def test_foto_modelo_inexistente_404(client, admin_headers):
    assert _subir(client, admin_headers, 9999, _png(10, 10)).status_code == 404


def test_fotos_nombre_raro_404(client):
    assert client.get("/api/v1/fotos/..%2F..%2Fetc%2Fpasswd").status_code == 404
    assert client.get("/api/v1/fotos/no-existe.webp").status_code == 404
    assert client.get("/api/v1/fotos/00000000-0000-0000-0000-000000000000.webp").status_code == 404


def _png_con_dimensiones_falsas(ancho: int, alto: int) -> bytes:
    """PNG chico cuyo encabezado dice medir ancho x alto (bomba de descompresión)."""
    import struct
    import zlib

    datos = bytearray(_png(1, 1))
    ihdr = 8 + 8  # firma + (longitud, tipo)
    datos[ihdr:ihdr + 8] = struct.pack(">II", ancho, alto)
    crc = zlib.crc32(bytes(datos[12:ihdr + 13])) & 0xFFFFFFFF
    datos[ihdr + 13:ihdr + 17] = struct.pack(">I", crc)
    return bytes(datos)


def test_foto_gigante_422(client, admin_headers, crear_modelo):
    m = crear_modelo()
    for lado in (20000, 9000):  # 400 MP (Pillow la rechaza) y 81 MP (Pillow la decodificaría)
        r = _subir(client, admin_headers, m["id"], _png_con_dimensiones_falsas(lado, lado))
        assert r.status_code == 422, (lado, r.text)
        assert "grande" in r.json()["detail"]


def test_foto_formato_no_permitido_422(client, admin_headers, crear_modelo):
    m = crear_modelo()
    buf = io.BytesIO()
    Image.new("RGB", (20, 20)).save(buf, format="GIF")
    r = _subir(client, admin_headers, m["id"], buf.getvalue(), nombre="a.gif", tipo="image/gif")
    assert r.status_code == 422


def test_subir_foto_no_bloquea_el_servidor():
    """Se procesa en el threadpool: con un solo worker, una foto pesada no debe congelar a los demás."""
    import inspect

    from app.routers.modelos import subir_foto

    assert not inspect.iscoroutinefunction(subir_foto)


def test_foto_commit_fallido_no_deja_archivo(client, admin_headers, crear_modelo, monkeypatch):
    import pytest
    from sqlalchemy.orm import Session

    m = crear_modelo()
    antes = set(os.listdir(os.environ["MEDIA_DIR"]))

    def _falla(self):
        raise RuntimeError("commit falló")

    monkeypatch.setattr(Session, "commit", _falla)
    with pytest.raises(RuntimeError):
        _subir(client, admin_headers, m["id"], _png(50, 50))
    assert set(os.listdir(os.environ["MEDIA_DIR"])) == antes
