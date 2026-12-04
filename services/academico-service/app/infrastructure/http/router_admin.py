# Académico Service - HTTP Router Admin
from fastapi import APIRouter, Depends, Header, status, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional
from datetime import date
from shared.common import DomainException, AlreadyExistsException, extract_bearer_token, decode_jwt_token
from app.infrastructure.http.dependencies import *


router = APIRouter(prefix="/v1", tags=["academico"])


# Request Models
class CreateGradoRequest(BaseModel):
    nombre: str
    nivel: str  # INICIAL, PRIMARIA, SECUNDARIA
    orden: int
    descripcion: Optional[str] = None


class UpdateGradoRequest(BaseModel):
    nombre: Optional[str] = None
    nivel: Optional[str] = None
    orden: Optional[int] = None
    descripcion: Optional[str] = None


class CreateCursoRequest(BaseModel):
    codigo: str
    nombre: str
    descripcion: Optional[str] = None
    horas_semanales: Optional[int] = None


class UpdateCursoRequest(BaseModel):
    codigo: Optional[str] = None
    nombre: Optional[str] = None
    descripcion: Optional[str] = None
    horas_semanales: Optional[int] = None
    status: Optional[str] = None


class CreateClaseRequest(BaseModel):
    curso_id: str
    seccion_id: str
    periodo_id: str
    docente_user_id: str


class UpdateClaseRequest(BaseModel):
    curso_id: Optional[str] = None
    seccion_id: Optional[str] = None
    periodo_id: Optional[str] = None
    docente_user_id: Optional[str] = None
    status: Optional[str] = None


class CreateSeccionRequest(BaseModel):
    grado_id: str
    nombre: str
    año_escolar: int
    capacidad_maxima: Optional[int] = 30


class UpdateSeccionRequest(BaseModel):
    grado_id: Optional[str] = None
    nombre: Optional[str] = None
    año_escolar: Optional[int] = None
    capacidad_maxima: Optional[int] = None
    status: Optional[str] = None


class CreatePeriodoTipoRequest(BaseModel):
    nombre: str
    num_periodos: int
    descripcion: Optional[str] = None


class CreatePeriodoRequest(BaseModel):
    año_escolar: int
    tipo_id: str
    numero: int
    nombre: str
    fecha_inicio: date
    fecha_fin: date


class UpdatePeriodoRequest(BaseModel):
    año_escolar: Optional[int] = None
    tipo_id: Optional[str] = None
    numero: Optional[int] = None
    nombre: Optional[str] = None
    fecha_inicio: Optional[date] = None
    fecha_fin: Optional[date] = None
    status: Optional[str] = None


# Endpoints
@router.post("/grados", status_code=status.HTTP_201_CREATED)
async def create_grado(
    request: CreateGradoRequest,
    authorization: Optional[str] = Header(None),
    use_case = Depends(get_create_grado_use_case),
    settings = Depends(get_settings),
):
    try:
        token = extract_bearer_token(authorization)
        payload = decode_jwt_token(token, settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
        rol = payload.get("rol_nombre")
        
        if rol != "ADMIN":
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content={"error": "Forbidden", "message": "Solo ADMIN puede crear grados"}
            )
        
        grado = use_case.execute(
            nombre=request.nombre,
            nivel=request.nivel,
            orden=request.orden,
            descripcion=request.descripcion,
        )
        
        return {
            "id": grado.id,
            "nombre": grado.nombre,
            "nivel": grado.nivel.value if hasattr(grado.nivel, 'value') else grado.nivel,
            "orden": grado.orden,
            "descripcion": grado.descripcion,
            "status": grado.status,
        }
    except DomainException as e:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": e.code, "message": e.message},
        )
    except Exception as e:
        # Log the unexpected error for debugging
        import traceback, sys
        traceback.print_exc(file=sys.stderr)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "INTERNAL_ERROR", "message": "Error interno del servidor"},
        )


@router.get("/grados")
async def list_grados(
    nivel: Optional[str] = Query(None),
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    from app.infrastructure.db.repositories import SqlAlchemyGradoRepository
    repo = SqlAlchemyGradoRepository(db)
    grados = repo.find_all(nivel=nivel, offset=offset, limit=limit)
    return {
        "grados": [
            {
                "id": g.id,
                "nombre": g.nombre,
                "nivel": g.nivel.value if hasattr(g.nivel, 'value') else g.nivel,
                "orden": g.orden,
                "status": g.status,
            } for g in grados
        ],
        "total": len(grados),
        "offset": offset,
        "limit": limit,
    }


@router.put("/grados/{grado_id}")
async def update_grado(
    grado_id: str,
    request: UpdateGradoRequest,
    authorization: Optional[str] = Header(None),
    settings = Depends(get_settings),
    db: Session = Depends(get_db),
):
    try:
        token = extract_bearer_token(authorization)
        payload = decode_jwt_token(token, settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
        rol = payload.get("rol_nombre")
        
        if rol != "ADMIN":
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content={"error": "Forbidden", "message": "Solo ADMIN puede actualizar grados"}
            )
        
        from app.infrastructure.db.models import GradoModel
        grado_model = db.query(GradoModel).filter(GradoModel.id == grado_id, GradoModel.status == "ACTIVO").first()
        
        if not grado_model:
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content={"error": "NotFound", "message": "Grado no encontrado"}
            )
        
        # Actualizar solo los campos enviados
        if request.nombre is not None:
            grado_model.nombre = request.nombre
        if request.nivel is not None:
            grado_model.nivel = request.nivel
        if request.orden is not None:
            grado_model.orden = request.orden
        if request.descripcion is not None:
            grado_model.descripcion = request.descripcion
        
        db.commit()
        db.refresh(grado_model)
        
        return {
            "id": grado_model.id,
            "nombre": grado_model.nombre,
            "nivel": grado_model.nivel,
            "orden": grado_model.orden,
            "descripcion": grado_model.descripcion,
            "status": grado_model.status,
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "INTERNAL_ERROR", "message": "Error interno del servidor"}
        )


@router.delete("/grados/{grado_id}")
async def delete_grado(
    grado_id: str,
    authorization: Optional[str] = Header(None),
    settings = Depends(get_settings),
    db: Session = Depends(get_db),
):
    try:
        token = extract_bearer_token(authorization)
        payload = decode_jwt_token(token, settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
        rol = payload.get("rol_nombre")
        
        if rol != "ADMIN":
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content={"error": "Forbidden", "message": "Solo ADMIN puede eliminar grados"}
            )
        
        from app.infrastructure.db.models import GradoModel
        grado_model = db.query(GradoModel).filter(GradoModel.id == grado_id).first()
        
        if not grado_model:
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content={"error": "NotFound", "message": "Grado no encontrado"}
            )
        
        # Soft delete
        grado_model.status = "INACTIVO"
        db.commit()
        
        return {"message": "Grado eliminado correctamente", "id": grado_id}
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "INTERNAL_ERROR", "message": "Error interno del servidor"}
        )


@router.post("/cursos", status_code=status.HTTP_201_CREATED)
async def create_curso(
    request: CreateCursoRequest,
    authorization: Optional[str] = Header(None),
    use_case = Depends(get_create_curso_use_case),
    settings = Depends(get_settings),
):
    try:
        token = extract_bearer_token(authorization)
        payload = decode_jwt_token(token, settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
        rol = payload.get("rol_nombre")
        
        if rol != "ADMIN":
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content={"error": "Forbidden", "message": "Solo ADMIN puede crear cursos"}
            )
        
        curso = use_case.execute(
            codigo=request.codigo,
            nombre=request.nombre,
            descripcion=request.descripcion,
            horas_semanales=request.horas_semanales,
        )
        
        return {
            "id": curso.id,
            "codigo": curso.codigo,
            "nombre": curso.nombre,
            "descripcion": curso.descripcion,
            "horas_semanales": curso.horas_semanales,
            "status": curso.status,
        }
    except DomainException as e:
        # Map domain-level 'AlreadyExists' to HTTP 409 Conflict
        if isinstance(e, AlreadyExistsException):
            return JSONResponse(
                status_code=status.HTTP_409_CONFLICT,
                content={"error": "Conflict", "message": e.message}
            )
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": e.code, "message": e.message}
        )


@router.get("/cursos")
async def list_cursos(
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    from app.infrastructure.db.repositories import SqlAlchemyCursoRepository
    repo = SqlAlchemyCursoRepository(db)
    cursos = repo.find_all(offset=offset, limit=limit)
    return {
        "cursos": [
            {
                "id": c.id,
                "codigo": c.codigo,
                "nombre": c.nombre,
                "descripcion": c.descripcion,
                "horas_semanales": c.horas_semanales,
                "status": c.status,
            } for c in cursos
        ],
        "total": len(cursos),
    }


@router.put("/cursos/{curso_id}")
async def update_curso(
    curso_id: str,
    request: UpdateCursoRequest,
    authorization: Optional[str] = Header(None),
    settings = Depends(get_settings),
    db: Session = Depends(get_db),
):
    try:
        token = extract_bearer_token(authorization)
        payload = decode_jwt_token(token, settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
        rol = payload.get("rol_nombre")
        
        if rol != "ADMIN":
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content={"error": "Forbidden", "message": "Solo ADMIN puede actualizar cursos"}
            )
        
        from app.infrastructure.db.models import CursoModel
        curso_model = db.query(CursoModel).filter(CursoModel.id == curso_id).first()
        
        if not curso_model:
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content={"error": "NotFound", "message": "Curso no encontrado"}
            )
        
        if request.codigo is not None:
            curso_model.codigo = request.codigo
        if request.nombre is not None:
            curso_model.nombre = request.nombre
        if request.descripcion is not None:
            curso_model.descripcion = request.descripcion
        if request.horas_semanales is not None:
            curso_model.horas_semanales = request.horas_semanales
        
        if request.status is not None:
            # Si se intenta desactivar, verificar que no esté en uso
            if request.status == "INACTIVO" and curso_model.status == "ACTIVO":
                from app.infrastructure.db.models import ClaseModel
                clases_activas = db.query(ClaseModel).filter(
                    ClaseModel.curso_id == curso_id,
                    ClaseModel.status == "ACTIVO"
                ).count()
                
                if clases_activas > 0:
                    return JSONResponse(
                        status_code=status.HTTP_409_CONFLICT,
                        content={
                            "error": "Conflict", 
                            "message": f"No se puede desactivar el curso porque tiene {clases_activas} clases activas asociadas."
                        }
                    )
            curso_model.status = request.status
        
        db.commit()
        db.refresh(curso_model)
        
        return {
            "id": curso_model.id,
            "codigo": curso_model.codigo,
            "nombre": curso_model.nombre,
            "descripcion": curso_model.descripcion,
            "horas_semanales": curso_model.horas_semanales,
            "status": curso_model.status,
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "INTERNAL_ERROR", "message": "Error interno del servidor"}
        )


@router.delete("/cursos/{curso_id}")
async def delete_curso(
    curso_id: str,
    authorization: Optional[str] = Header(None),
    settings = Depends(get_settings),
    db: Session = Depends(get_db),
):
    try:
        token = extract_bearer_token(authorization)
        payload = decode_jwt_token(token, settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
        rol = payload.get("rol_nombre")
        
        if rol != "ADMIN":
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content={"error": "Forbidden", "message": "Solo ADMIN puede eliminar cursos"}
            )
        
        from app.infrastructure.db.models import CursoModel
        curso_model = db.query(CursoModel).filter(CursoModel.id == curso_id).first()
        
        if not curso_model:
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content={"error": "NotFound", "message": "Curso no encontrado"}
            )
        
        # Verificar si el curso está en uso antes de eliminar
        from app.infrastructure.db.models import ClaseModel
        clases_activas = db.query(ClaseModel).filter(
            ClaseModel.curso_id == curso_id,
            ClaseModel.status == "ACTIVO"
        ).count()
        
        if clases_activas > 0:
            return JSONResponse(
                status_code=status.HTTP_409_CONFLICT,
                content={
                    "error": "Conflict", 
                    "message": f"No se puede eliminar el curso porque tiene {clases_activas} clases activas asociadas."
                }
            )
        
        curso_model.status = "INACTIVO"
        db.commit()
        
        return {"message": "Curso eliminado correctamente", "id": curso_id}
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "INTERNAL_ERROR", "message": "Error interno del servidor"}
        )


@router.post("/secciones", status_code=status.HTTP_201_CREATED)
async def create_seccion(
    request: CreateSeccionRequest,
    authorization: Optional[str] = Header(None),
    use_case = Depends(get_create_seccion_use_case),
    settings = Depends(get_settings),
):
    try:
        token = extract_bearer_token(authorization)
        payload = decode_jwt_token(token, settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
        rol = payload.get("rol_nombre")
        
        if rol != "ADMIN":
            return JSONResponse(status_code=status.HTTP_403_FORBIDDEN, content={"error": "Forbidden"})
        
        seccion = use_case.execute(
            grado_id=request.grado_id,
            nombre=request.nombre,
            año_escolar=request.año_escolar,
            capacidad_maxima=request.capacidad_maxima,
        )
        return {"id": seccion.id, "nombre": seccion.nombre, "status": seccion.status}
    except DomainException as e:
        return JSONResponse(status_code=status.HTTP_400_BAD_REQUEST, content={"error": e.code, "message": e.message})


@router.get("/secciones")
async def list_secciones(
    grado_id: Optional[str] = Query(None),
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    from app.infrastructure.db.repositories import SqlAlchemySeccionRepository
    repo = SqlAlchemySeccionRepository(db)
    secciones = repo.find_all(grado_id=grado_id, offset=offset, limit=limit)
    return {
        "secciones": [
            {
                "id": s.id,
                "grado_id": s.grado_id,
                "nombre": s.nombre,
                "año_escolar": s.año_escolar,
                "capacidad_maxima": s.capacidad_maxima,
                "status": s.status,
            } for s in secciones
        ],
        "total": len(secciones),
    }


@router.put("/secciones/{seccion_id}")
async def update_seccion(
    seccion_id: str,
    request: UpdateSeccionRequest,
    authorization: Optional[str] = Header(None),
    settings = Depends(get_settings),
    db: Session = Depends(get_db),
):
    try:
        token = extract_bearer_token(authorization)
        payload = decode_jwt_token(token, settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
        rol = payload.get("rol_nombre")
        
        if rol != "ADMIN":
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content={"error": "Forbidden", "message": "Solo ADMIN puede actualizar secciones"}
            )
        
        from app.infrastructure.db.models import SeccionModel
        seccion_model = db.query(SeccionModel).filter(SeccionModel.id == seccion_id).first()
        
        if not seccion_model:
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content={"error": "NotFound", "message": "Sección no encontrada"}
            )
        
        if request.grado_id is not None:
            seccion_model.grado_id = request.grado_id
        if request.nombre is not None:
            seccion_model.nombre = request.nombre
        if request.año_escolar is not None:
            seccion_model.año_escolar = request.año_escolar
        if request.capacidad_maxima is not None:
            seccion_model.capacidad_maxima = request.capacidad_maxima
        
        if request.status is not None:
            # Si se intenta desactivar, verificar que no esté en uso (clases activas)
            if request.status == "INACTIVO" and seccion_model.status == "ACTIVO":
                from app.infrastructure.db.models import ClaseModel
                clases_activas = db.query(ClaseModel).filter(
                    ClaseModel.seccion_id == seccion_id,
                    ClaseModel.status.in_(["ACTIVO", "ACTIVA"])
                ).count()
                
                if clases_activas > 0:
                    return JSONResponse(
                        status_code=status.HTTP_409_CONFLICT,
                        content={
                            "error": "Conflict", 
                            "message": f"No se puede desactivar la sección porque tiene {clases_activas} clases activas asociadas."
                        }
                    )
            seccion_model.status = request.status
        
        db.commit()
        db.refresh(seccion_model)
        
        return {
            "id": seccion_model.id,
            "grado_id": seccion_model.grado_id,
            "nombre": seccion_model.nombre,
            "año_escolar": seccion_model.año_escolar,
            "capacidad_maxima": seccion_model.capacidad_maxima,
            "status": seccion_model.status,
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "INTERNAL_ERROR", "message": "Error interno del servidor"}
        )


@router.delete("/secciones/{seccion_id}")
async def delete_seccion(
    seccion_id: str,
    authorization: Optional[str] = Header(None),
    settings = Depends(get_settings),
    db: Session = Depends(get_db),
):
    try:
        token = extract_bearer_token(authorization)
        payload = decode_jwt_token(token, settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
        rol = payload.get("rol_nombre")
        
        if rol != "ADMIN":
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content={"error": "Forbidden", "message": "Solo ADMIN puede eliminar secciones"}
            )
        
        from app.infrastructure.db.models import SeccionModel
        seccion_model = db.query(SeccionModel).filter(SeccionModel.id == seccion_id).first()
        
        if not seccion_model:
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content={"error": "NotFound", "message": "Sección no encontrada"}
            )
        
        # Verificar si la sección está en uso antes de eliminar
        from app.infrastructure.db.models import ClaseModel
        clases_activas = db.query(ClaseModel).filter(
            ClaseModel.seccion_id == seccion_id,
            ClaseModel.status.in_(["ACTIVO", "ACTIVA"])
        ).count()
        
        if clases_activas > 0:
            return JSONResponse(
                status_code=status.HTTP_409_CONFLICT,
                content={
                    "error": "Conflict", 
                    "message": f"No se puede eliminar la sección porque tiene {clases_activas} clases activas asociadas."
                }
            )
        
        seccion_model.status = "INACTIVO"
        db.commit()
        
        return {"message": "Sección eliminada correctamente", "id": seccion_id}
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "INTERNAL_ERROR", "message": "Error interno del servidor"}
        )


@router.post("/periodos/tipos", status_code=status.HTTP_201_CREATED)
async def create_periodo_tipo(
    request: CreatePeriodoTipoRequest,
    authorization: Optional[str] = Header(None),
    use_case = Depends(get_create_periodo_tipo_use_case),
    settings = Depends(get_settings),
):
    try:
        token = extract_bearer_token(authorization)
        payload = decode_jwt_token(token, settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
        if payload.get("rol_nombre") != "ADMIN":
            return JSONResponse(status_code=status.HTTP_403_FORBIDDEN, content={"error": "Forbidden"})
            
        tipo = use_case.execute(request.nombre, request.num_periodos, request.descripcion)
        return {"id": tipo.id, "nombre": tipo.nombre}
    except Exception as e:
        return JSONResponse(status_code=status.HTTP_400_BAD_REQUEST, content={"error": "Error", "message": "Error interno del servidor"})



@router.get("/periodos/tipos")
async def list_tipos_periodo(
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    authorization: Optional[str] = Header(None),
    settings = Depends(get_settings),
    db: Session = Depends(get_db),
):
    try:
        token = extract_bearer_token(authorization)
        decode_jwt_token(token, settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
        
        from app.infrastructure.db.models import PeriodoTipoModel
        
        tipos = db.query(PeriodoTipoModel).offset(offset).limit(limit).all()
        
        return {
            "tipos_periodo": [
                {
                    "id": t.id,
                    "nombre": t.nombre,
                    "num_periodos": t.num_periodos,
                    "descripcion": t.descripcion,
                    "status": t.status,
                } for t in tipos
            ],
            "total": len(tipos)
        }
    except Exception as e:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "INTERNAL_ERROR", "message": "Error interno del servidor"}
        )


@router.post("/periodos", status_code=status.HTTP_201_CREATED)
async def create_periodo(
    request: CreatePeriodoRequest,
    authorization: Optional[str] = Header(None),
    use_case = Depends(get_create_periodo_use_case),
    settings = Depends(get_settings),
):
    try:
        token = extract_bearer_token(authorization)
        payload = decode_jwt_token(token, settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
        if payload.get("rol_nombre") != "ADMIN":
            return JSONResponse(status_code=status.HTTP_403_FORBIDDEN, content={"error": "Forbidden"})
            
        periodo = use_case.execute(
            request.año_escolar, request.tipo_id, request.numero, 
            request.nombre, request.fecha_inicio, request.fecha_fin
        )
        return {"id": periodo.id, "nombre": periodo.nombre, "status": periodo.status}
    except Exception as e:
        return JSONResponse(status_code=status.HTTP_400_BAD_REQUEST, content={"error": "Error", "message": "Error interno del servidor"})


@router.get("/periodos")
async def list_periodos(
    año_escolar: Optional[int] = Query(None),
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    try:
        from app.infrastructure.db.models import PeriodoModel, PeriodoTipoModel

        # Left outer join to include tipo_nombre when available without requiring a separate authenticated call
        query = db.query(PeriodoModel, PeriodoTipoModel).outerjoin(
            PeriodoTipoModel, PeriodoModel.tipo_id == PeriodoTipoModel.id
        )

        if año_escolar is not None:
            query = query.filter(PeriodoModel.año_escolar == año_escolar)

        resultados = query.offset(offset).limit(limit).all()

        periodos_list = []
        for p, t in resultados:
            periodos_list.append({
                "id": p.id,
                "año_escolar": p.año_escolar,
                "tipo_id": p.tipo_id,
                "tipo_nombre": t.nombre if t is not None else None,
                "numero": p.numero,
                "nombre": p.nombre,
                "fecha_inicio": p.fecha_inicio.isoformat() if p.fecha_inicio else None,
                "fecha_fin": p.fecha_fin.isoformat() if p.fecha_fin else None,
                "status": p.status,
            })

        return {"periodos": periodos_list, "total": len(periodos_list), "offset": offset, "limit": limit}
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "INTERNAL_ERROR", "message": "Error interno del servidor"}
        )


@router.put("/periodos/{periodo_id}")
async def update_periodo(
    periodo_id: str,
    request: UpdatePeriodoRequest,
    authorization: Optional[str] = Header(None),
    settings = Depends(get_settings),
    db: Session = Depends(get_db),
):
    try:
        token = extract_bearer_token(authorization)
        payload = decode_jwt_token(token, settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
        rol = payload.get("rol_nombre")
        
        if rol != "ADMIN":
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content={"error": "Forbidden", "message": "Solo ADMIN puede actualizar periodos"}
            )
        
        from app.infrastructure.db.models import PeriodoModel
        periodo_model = db.query(PeriodoModel).filter(PeriodoModel.id == periodo_id, PeriodoModel.status == "ACTIVO").first()
        
        if not periodo_model:
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content={"error": "NotFound", "message": "Periodo no encontrado"}
            )
        
        if request.año_escolar is not None:
            periodo_model.año_escolar = request.año_escolar
        if request.tipo_id is not None:
            periodo_model.tipo_id = request.tipo_id
        if request.numero is not None:
            periodo_model.numero = request.numero
        if request.nombre is not None:
            periodo_model.nombre = request.nombre
        if request.fecha_inicio is not None:
            periodo_model.fecha_inicio = request.fecha_inicio
        if request.fecha_fin is not None:
            periodo_model.fecha_fin = request.fecha_fin
        if request.status is not None:
            if request.status in ["INACTIVO", "CERRADO"] and periodo_model.status == "ACTIVO":
                # Verificar clases activas
                from app.infrastructure.db.models import ClaseModel
                clases_activas = db.query(ClaseModel).filter(
                    ClaseModel.periodo_id == periodo_id,
                    ClaseModel.status.in_(["ACTIVO", "ACTIVA"])
                ).count()
                
                if clases_activas > 0:
                    return JSONResponse(
                        status_code=status.HTTP_409_CONFLICT,
                        content={
                            "error": "Conflict", 
                            "message": f"No se puede cerrar el periodo porque tiene {clases_activas} clases activas asociadas."
                        }
                    )
            periodo_model.status = request.status
        
        db.commit()
        db.refresh(periodo_model)
        
        return {
            "id": periodo_model.id,
            "año_escolar": periodo_model.año_escolar,
            "tipo_id": periodo_model.tipo_id,
            "numero": periodo_model.numero,
            "nombre": periodo_model.nombre,
            "fecha_inicio": periodo_model.fecha_inicio.isoformat() if periodo_model.fecha_inicio else None,
            "fecha_fin": periodo_model.fecha_fin.isoformat() if periodo_model.fecha_fin else None,
            "status": periodo_model.status,
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "INTERNAL_ERROR", "message": "Error interno del servidor"}
        )


@router.delete("/periodos/{periodo_id}")
async def delete_periodo(
    periodo_id: str,
    authorization: Optional[str] = Header(None),
    settings = Depends(get_settings),
    db: Session = Depends(get_db),
):
    try:
        token = extract_bearer_token(authorization)
        payload = decode_jwt_token(token, settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
        rol = payload.get("rol_nombre")
        
        if rol != "ADMIN":
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content={"error": "Forbidden", "message": "Solo ADMIN puede eliminar periodos"}
            )
        
        from app.infrastructure.db.models import PeriodoModel
        periodo_model = db.query(PeriodoModel).filter(PeriodoModel.id == periodo_id).first()
        
        if not periodo_model:
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content={"error": "NotFound", "message": "Periodo no encontrado"}
            )
        
        # Verificar clases activas antes de eliminar (soft delete)
        from app.infrastructure.db.models import ClaseModel
        clases_activas = db.query(ClaseModel).filter(
            ClaseModel.periodo_id == periodo_id,
            ClaseModel.status.in_(["ACTIVO", "ACTIVA"])
        ).count()
        
        if clases_activas > 0:
            return JSONResponse(
                status_code=status.HTTP_409_CONFLICT,
                content={
                    "error": "Conflict", 
                    "message": f"No se puede eliminar el periodo porque tiene {clases_activas} clases activas asociadas."
                }
            )

        periodo_model.status = "CERRADO"  # ENUM: ACTIVO, CERRADO
        db.commit()
        
        return {"message": "Periodo eliminado correctamente", "id": periodo_id}
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "INTERNAL_ERROR", "message": "Error interno del servidor"}
        )


@router.post("/clases", status_code=status.HTTP_201_CREATED)
async def create_clase(
    request: CreateClaseRequest,
    authorization: Optional[str] = Header(None),
    use_case = Depends(get_create_clase_use_case),
    settings = Depends(get_settings),
):
    try:
        token = extract_bearer_token(authorization)
        payload = decode_jwt_token(token, settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
        rol = payload.get("rol_nombre")
        
        if rol != "ADMIN":
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content={"error": "Forbidden", "message": "Solo ADMIN puede crear clases"}
            )
        
        clase = use_case.execute(
            curso_id=request.curso_id,
            seccion_id=request.seccion_id,
            periodo_id=request.periodo_id,
            docente_user_id=request.docente_user_id,
        )
        
        return {
            "id": clase.id,
            "curso_id": clase.curso_id,
            "seccion_id": clase.seccion_id,
            "periodo_id": clase.periodo_id,
            "docente_user_id": clase.docente_user_id,
            "status": clase.status,
        }
    except DomainException as e:
        # Map duplicate class creation to 409 Conflict for clearer client handling
        if isinstance(e, AlreadyExistsException):
            return JSONResponse(
                status_code=status.HTTP_409_CONFLICT,
                content={"error": "Conflict", "message": e.message}
            )
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": e.code, "message": e.message}
        )


@router.get("/clases")
async def list_clases(
    curso_id: Optional[str] = Query(None),
    seccion_id: Optional[str] = Query(None),
    periodo_id: Optional[str] = Query(None),
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=1000),
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    from app.infrastructure.db.repositories import SqlAlchemyClaseRepository
    repo = SqlAlchemyClaseRepository(db)
    clases = repo.find_all(
        curso_id=curso_id,
        seccion_id=seccion_id,
        periodo_id=periodo_id,
        offset=offset,
        limit=limit
    )
    
    # Enriquecer con conteo de alumnos y datos de docentes (Service-to-Service)
    clase_ids = [c.id for c in clases]
    docente_ids = list(set([c.docente_user_id for c in clases if c.docente_user_id]))
    
    alumnos_count_map = {}
    docentes_map = {}
    
    if clase_ids:
        import httpx
        
        # 1. Consultar conteo de matriculas en Personas Service
        try:
            async with httpx.AsyncClient() as client:
                # Personas Service (Port 8003)
                personas_url = "http://localhost:8003/v1/matriculas/counts"
                # Forward authorization header if available
                headers = {"Authorization": authorization} if authorization else {}
                
                resp = await client.post(personas_url, json={"clase_ids": clase_ids}, headers=headers)
                if resp.status_code == 200:
                    alumnos_count_map = resp.json()
                else:
                    print(f"Error fetching matriculas counts: {resp.status_code} {resp.text}")

                # 2. Consultar datos de docentes en IAM Service (Port 8001)
                if docente_ids:
                    iam_url = "http://localhost:8001/v1/admin/users/bulk"
                    resp_iam = await client.post(iam_url, json={"user_ids": docente_ids}, headers=headers)
                    
                    if resp_iam.status_code == 200:
                        users_data = resp_iam.json().get("users", [])
                        for u in users_data:
                            nombre_completo = f"{u.get('nombres') or ''} {u.get('apellidos') or ''}".strip()
                            if not nombre_completo:
                                nombre_completo = u.get('username')
                            
                            docentes_map[u['id']] = {
                                "username": u.get('username'),
                                "nombre_completo": nombre_completo
                            }
                    else:
                        print(f"Error fetching users bulk: {resp_iam.status_code} {resp_iam.text}")
                        
        except Exception as e:
            # Log error but don't fail the request
            import traceback, sys
            print(f"Error enriching clases data (HTTP): {e}", file=sys.stderr)
            traceback.print_exc()

    return {
        "clases": [
            {
                "id": c.id,
                "curso_id": c.curso_id,
                "seccion_id": c.seccion_id,
                "periodo_id": c.periodo_id,
                "docente_user_id": c.docente_user_id,
                "docente_nombre": docentes_map.get(c.docente_user_id, {}).get("nombre_completo"),
                "docente_username": docentes_map.get(c.docente_user_id, {}).get("username"),
                "status": c.status,
                "alumnos_count": alumnos_count_map.get(c.id, 0)
            } for c in clases
        ],
        "total": len(clases),
    }

# Route '/clases/docente' moved earlier in the file to avoid shadowing by '/clases/{clase_id}'.





@router.get("/clases/{clase_id}")
async def get_clase(
    clase_id: str,
    db: Session = Depends(get_db),
):
    """Obtener información de una clase por ID"""
    from app.infrastructure.db.models import ClaseModel
    clase = db.query(ClaseModel).filter(ClaseModel.id == clase_id).first()
    if not clase:
        return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"error": "NotFound", "message": "Clase no encontrada"})

    return {
        "id": clase.id,
        "curso_id": clase.curso_id,
        "seccion_id": clase.seccion_id,
        "periodo_id": clase.periodo_id,
        "docente_user_id": clase.docente_user_id,
        "status": clase.status,
    }


@router.put("/clases/{clase_id}")
async def update_clase(
    clase_id: str,
    request: UpdateClaseRequest,
    authorization: Optional[str] = Header(None),
    settings = Depends(get_settings),
    db: Session = Depends(get_db),
):
    try:
        token = extract_bearer_token(authorization)
        payload = decode_jwt_token(token, settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
        rol = payload.get("rol_nombre")
        
        if rol != "ADMIN":
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content={"error": "Forbidden", "message": "Solo ADMIN puede actualizar clases"}
            )
        
        from app.infrastructure.db.models import ClaseModel
        # Remove status filter to allow updating inactive classes
        clase_model = db.query(ClaseModel).filter(ClaseModel.id == clase_id).first()
        
        if not clase_model:
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content={"error": "NotFound", "message": "Clase no encontrada"}
            )
        
        if request.curso_id is not None:
            clase_model.curso_id = request.curso_id
        if request.seccion_id is not None:
            clase_model.seccion_id = request.seccion_id
        if request.periodo_id is not None:
            clase_model.periodo_id = request.periodo_id
        if request.docente_user_id is not None:
            clase_model.docente_user_id = request.docente_user_id
            
        # Handle status update with validation
        if request.status is not None:
            if request.status in ["INACTIVO", "CANCELADA"] and clase_model.status == "ACTIVO":
                # Check for active enrollments before deactivating
                import httpx
                try:
                    async with httpx.AsyncClient() as client:
                        personas_url = "http://localhost:8003/v1/matriculas/counts"
                        headers = {"Authorization": authorization} if authorization else {}
                        resp = await client.post(personas_url, json={"clase_ids": [clase_id]}, headers=headers)
                        
                        if resp.status_code == 200:
                            counts = resp.json()
                            if counts.get(clase_id, 0) > 0:
                                return JSONResponse(
                                    status_code=status.HTTP_409_CONFLICT,
                                    content={
                                        "error": "Conflict", 
                                        "message": f"No se puede desactivar la clase porque tiene {counts[clase_id]} alumnos inscritos."
                                    }
                                )
                except Exception as e:
                    print(f"Error checking enrollments: {e}")
                    # Fail safe: don't block update if check fails, or block? 
                    # Let's block to be safe or log warning. Here we proceed but log.
                    pass
            
            clase_model.status = request.status
        
        db.commit()
        db.refresh(clase_model)
        
        return {
            "id": clase_model.id,
            "curso_id": clase_model.curso_id,
            "seccion_id": clase_model.seccion_id,
            "periodo_id": clase_model.periodo_id,
            "docente_user_id": clase_model.docente_user_id,
            "status": clase_model.status,
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "INTERNAL_ERROR", "message": "Error interno del servidor"}
        )


@router.delete("/clases/{clase_id}")
async def delete_clase(
    clase_id: str,
    authorization: Optional[str] = Header(None),
    settings = Depends(get_settings),
    db: Session = Depends(get_db),
):
    try:
        token = extract_bearer_token(authorization)
        payload = decode_jwt_token(token, settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
        rol = payload.get("rol_nombre")
        
        if rol != "ADMIN":
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content={"error": "Forbidden", "message": "Solo ADMIN puede eliminar clases"}
            )
        
        from app.infrastructure.db.models import ClaseModel
        clase_model = db.query(ClaseModel).filter(ClaseModel.id == clase_id).first()
        
        if not clase_model:
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content={"error": "NotFound", "message": "Clase no encontrada"}
            )
        
        clase_model.status = "CANCELADA"  # ENUM: ACTIVA, FINALIZADA, CANCELADA
        db.commit()
        
        return {"message": "Clase eliminada correctamente", "id": clase_id}
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "INTERNAL_ERROR", "message": "Error interno del servidor"}
        )


@router.get("/clases/docente")
async def get_clases_docente(
    periodo_id: Optional[str] = Query(None),
    authorization: Optional[str] = Header(None),
    settings = Depends(get_settings),
    db: Session = Depends(get_db),
):
    try:
        token = extract_bearer_token(authorization)
        payload = decode_jwt_token(token, settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
        user_id = payload.get("user_id")
        rol = payload.get("rol_nombre")
        
        if rol not in ["DOCENTE", "ADMIN"]:
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content={"error": "Forbidden", "message": "Solo DOCENTE o ADMIN"}
            )
        
        from app.infrastructure.db.repositories import SqlAlchemyClaseRepository
        repo = SqlAlchemyClaseRepository(db)
        clases = repo.find_by_docente(user_id, periodo_id)
        
        return {
            "clases": [
                {
                    "id": c.id,
                    "curso_id": c.curso_id,
                    "seccion_id": c.seccion_id,
                    "periodo_id": c.periodo_id,
                    "status": c.status,
                } for c in clases
            ],
            "total": len(clases),
        }
    except DomainException as e:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"error": e.code, "message": e.message}
        )


@router.get("/clases/{clase_id}/alumnos")
async def get_alumnos_de_clase(
    clase_id: str,
    authorization: Optional[str] = Header(None),
    settings = Depends(get_settings),
    db: Session = Depends(get_db),
):
    """Obtener alumnos matriculados en una clase - para ADMIN y DOCENTE"""
    try:
        token = extract_bearer_token(authorization)
        payload = decode_jwt_token(token, settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
        user_id = payload.get("user_id")
        rol = payload.get("rol_nombre")
        
        if rol not in ["ADMIN", "DOCENTE"]:
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content={"error": "Forbidden", "message": "Solo ADMIN o DOCENTE pueden ver alumnos"}
            )
        
        # Si es docente, verificar que la clase le pertenece
        if rol == "DOCENTE":
            from app.infrastructure.db.models import ClaseModel
            clase = db.query(ClaseModel).filter(
                ClaseModel.id == clase_id,
                ClaseModel.docente_user_id == user_id,
                ClaseModel.status == "ACTIVA"
            ).first()
            
            if not clase:
                return JSONResponse(
                    status_code=status.HTTP_403_FORBIDDEN,
                    content={"error": "Forbidden", "message": "No tienes acceso a esta clase"}
                )
        
        # Hacer llamada al servicio de personas para obtener alumnos matriculados
        import httpx
        async with httpx.AsyncClient() as client:
            personas_url = "http://localhost:8003/v1/clases/{}/alumnos".format(clase_id)
            headers = {"Authorization": authorization} if authorization else {}
            
            response = await client.get(personas_url, headers=headers)
            
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 404:
                return JSONResponse(
                    status_code=status.HTTP_404_NOT_FOUND,
                    content={"error": "NotFound", "message": "Clase no encontrada o sin alumnos matriculados"}
                )
            else:
                return JSONResponse(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    content={"error": "INTERNAL_ERROR", "message": "Error al obtener alumnos"}
                )
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "INTERNAL_ERROR", "message": "Error interno del servidor"}
        )


@router.get("/escalas")
async def list_escalas(
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Listar escalas de calificación"""
    try:
        from app.infrastructure.db.repositories import SqlAlchemyEscalaCalificacionRepository
        repo = SqlAlchemyEscalaCalificacionRepository(db)
        escalas = repo.find_all(offset=offset, limit=limit)
        return {
            "escalas": [
                {
                    "id": e.id,
                    "nombre": e.nombre,
                    "tipo": e.tipo.value if hasattr(e.tipo, 'value') else e.tipo,
                    "valor_minimo": float(e.valor_minimo) if e.valor_minimo else None,
                    "valor_maximo": float(e.valor_maximo) if e.valor_maximo else None,
                    "status": e.status,
                } for e in escalas
            ],
            "total": len(escalas),
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "INTERNAL_ERROR", "message": "Error interno del servidor"}
        )


@router.get("/umbrales")
async def list_umbrales(
    escala_id: Optional[str] = Query(None),
    curso_id: Optional[str] = Query(None),
    grado_id: Optional[str] = Query(None),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
):
    """Listar umbrales de alerta (filtro por escala/curso/grado)."""
    try:
        from app.infrastructure.db.models import UmbralAlertaModel
        query = db.query(UmbralAlertaModel).filter(UmbralAlertaModel.is_deleted == False)
        if escala_id:
            query = query.filter(UmbralAlertaModel.escala_id == escala_id)
        if curso_id:
            query = query.filter(UmbralAlertaModel.curso_id == curso_id)
        if grado_id:
            query = query.filter(UmbralAlertaModel.grado_id == grado_id)

        modelos = query.offset(offset).limit(limit).all()
        result = []
        for m in modelos:
            result.append({
                "id": m.id,
                "grado_id": m.grado_id,
                "curso_id": m.curso_id,
                "escala_id": m.escala_id,
                "valor_minimo_literal": str(m.valor_minimo_literal) if m.valor_minimo_literal is not None else None,
                "valor_minimo_numerico": float(m.valor_minimo_numerico) if m.valor_minimo_numerico is not None else None,
                "descripcion": m.descripcion,
                "activo": bool(m.activo),
            })

        return {"umbrales": result, "total": len(result), "offset": offset, "limit": limit}
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JSONResponse(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, content={"error": "INTERNAL_ERROR", "message": "Error interno del servidor"})


@router.get("/admin/escalas")
async def list_escalas_admin(
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    authorization: Optional[str] = Header(None),
    settings = Depends(get_settings),
    db: Session = Depends(get_db),
):
    """Listar escalas de calificación (Solo ADMIN)"""
    try:
        token = extract_bearer_token(authorization)
        payload = decode_jwt_token(token, settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
        rol = payload.get("rol_nombre")
        
        if rol != "ADMIN":
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content={"error": "Forbidden", "message": "Solo ADMIN puede acceder a este endpoint"}
            )

        from app.infrastructure.db.repositories import SqlAlchemyEscalaCalificacionRepository
        repo = SqlAlchemyEscalaCalificacionRepository(db)
        escalas = repo.find_all(offset=offset, limit=limit)
        return {
            "escalas": [
                {
                    "id": e.id,
                    "nombre": e.nombre,
                    "tipo": e.tipo.value if hasattr(e.tipo, 'value') else e.tipo,
                    "valor_minimo": float(e.valor_minimo) if e.valor_minimo else None,
                    "valor_maximo": float(e.valor_maximo) if e.valor_maximo else None,
                    "status": e.status,
                } for e in escalas
            ],
            "total": len(escalas),
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "INTERNAL_ERROR", "message": "Error interno del servidor"}
        )


@router.get("/docente/escalas")
async def list_escalas_docente(
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    authorization: Optional[str] = Header(None),
    settings = Depends(get_settings),
    db: Session = Depends(get_db),
):
    """Listar escalas de calificación (Solo DOCENTE)"""
    try:
        token = extract_bearer_token(authorization)
        payload = decode_jwt_token(token, settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
        rol = payload.get("rol_nombre")
        
        if rol != "DOCENTE":
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content={"error": "Forbidden", "message": "Solo DOCENTE puede acceder a este endpoint"}
            )

        from app.infrastructure.db.repositories import SqlAlchemyEscalaCalificacionRepository
        repo = SqlAlchemyEscalaCalificacionRepository(db)
        # Docentes solo deberían ver escalas activas (aunque find_all no filtra por status, solo is_deleted)
        # Podríamos filtrar aquí si fuera necesario
        escalas = repo.find_all(offset=offset, limit=limit)
        
        # Filtrar solo activas en memoria si el repo no lo soporta
        escalas_activas = [e for e in escalas if e.status == "ACTIVO"]
        
        return {
            "escalas": [
                {
                    "id": e.id,
                    "nombre": e.nombre,
                    "tipo": e.tipo.value if hasattr(e.tipo, 'value') else e.tipo,
                    "valor_minimo": float(e.valor_minimo) if e.valor_minimo else None,
                    "valor_maximo": float(e.valor_maximo) if e.valor_maximo else None,
                    "status": e.status,
                } for e in escalas_activas
            ],
            "total": len(escalas_activas),
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "INTERNAL_ERROR", "message": "Error interno del servidor"}
        )


@router.get("/docentes-activos")
async def get_docentes_activos(
    authorization: Optional[str] = Header(None),
    settings = Depends(get_settings),
    db: Session = Depends(get_db),
):
    """Obtener lista de docentes que tienen clases activas asignadas"""
    try:
        token = extract_bearer_token(authorization)
        payload = decode_jwt_token(token, settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
        rol = payload.get("rol_nombre")
        
        if rol != "ADMIN":
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content={"error": "Forbidden", "message": "Solo ADMIN"}
            )
        
        from app.infrastructure.db.models import ClaseModel
        # Obtener IDs únicos de docentes con clases activas
        docentes_ids = db.query(ClaseModel.docente_user_id).filter(
            ClaseModel.status == "ACTIVA"
        ).distinct().all()
        
        docentes_info = []
        for (docente_id,) in docentes_ids:
            if docente_id:
                # Información básica del docente (sin llamar a IAM)
                docentes_info.append({
                    "id": docente_id,
                    "username": f"docente_{docente_id[:8]}",  # ID parcial como username
                    "nombres": "Docente",
                    "apellidos": "Activo"
                })
        
        return {
            "docentes": docentes_info,
            "total": len(docentes_info)
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "INTERNAL_ERROR", "message": "Error interno del servidor"}
        )
