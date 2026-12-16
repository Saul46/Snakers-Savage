from app.models import RolUsuario, Socio, TipoUbicacion, Ubicacion, Usuario
from app.seeds import sembrar


def test_semillas(db):
    assert {s.clave for s in db.query(Socio).all()} == {"NEGRO", "VERDE"}
    local = db.query(Ubicacion).filter_by(tipo=TipoUbicacion.LOCAL).all()
    assert [u.nombre for u in local] == ["Local"]
    assert db.query(Usuario).filter_by(username="admin", rol=RolUsuario.ADMIN).count() == 1


def test_semillas_idempotentes(db):
    sembrar(db)
    sembrar(db)
    assert db.query(Socio).count() == 2
    assert db.query(Ubicacion).count() == 1
    assert db.query(Usuario).filter_by(username="admin").count() == 1
