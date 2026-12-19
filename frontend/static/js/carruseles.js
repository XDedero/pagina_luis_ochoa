const duracionCortina = 1200;
const retardoHoverCortina = 550;

function crearDeslizadorImagenes(ventana, alCambiarAltura) {
    const fotos = [...ventana.querySelectorAll('picture')];
    const proporciones = fotos.map(foto => {
        const imagen = foto.querySelector('img');
        return Number(imagen.getAttribute('height')) / Number(imagen.getAttribute('width'));
    });
    const contenedorCarrusel = ventana.closest('[data-intervalo]');
    const intervalo = Number(contenedorCarrusel?.dataset.intervalo || 3500);
    const duracionDeslizamiento = Number(contenedorCarrusel?.dataset.duracionTransicion || 140);
    const indicadores = [...(contenedorCarrusel?.querySelectorAll('[data-carrusel-indicadores] > span') || [])];
    let visible = 0;
    let indiceSaliente = null;
    let avanceLateral = 0;
    let rotacion = null;
    let sesion = 0;
    let terminarDeslizamiento = null;

    function actualizarIndicadores(indice) {
        indicadores.forEach((punto, idx) => {
            punto.classList.toggle('es-activo', idx === indice);
        });
    }

    function alturaFoto(indice, ancho, alturaMax) {
        if (!fotos.length) return 0;
        return Math.min(alturaMax, ancho * proporciones[indice]);
    }

    function alturaInterpolada(ancho, alturaMax) {
        const alturaActual = alturaFoto(visible, ancho, alturaMax);
        const alturaAnterior = indiceSaliente === null
            ? alturaActual
            : alturaFoto(indiceSaliente, ancho, alturaMax);
        return alturaAnterior + (alturaActual - alturaAnterior) * avanceLateral;
    }

    function preparar(indice) {
        if (!fotos[indice]) return Promise.resolve(false);
        const imagen = fotos[indice].querySelector('img');
        imagen.loading = 'eager';
        return imagen.decode().then(() => true, () => false);
    }

    function deslizarFotos(indiceAnterior) {
        const anterior = fotos[indiceAnterior];
        const siguiente = fotos[visible];
        indiceSaliente = indiceAnterior;
        avanceLateral = 0;
        ventana.style.setProperty('--avance-lateral', 0);
        anterior.dataset.deslizamiento = 'salida';
        siguiente.dataset.deslizamiento = 'entrada';

        return new Promise(resolve => {
            let fotograma;
            let tiempoAnterior = performance.now();
            let transcurrido = 0;

            terminarDeslizamiento = () => {
                cancelAnimationFrame(fotograma);
                anterior.hidden = true;
                delete anterior.dataset.deslizamiento;
                delete siguiente.dataset.deslizamiento;
                ventana.style.removeProperty('--avance-lateral');
                indiceSaliente = null;
                alCambiarAltura?.();
                terminarDeslizamiento = null;
                resolve();
            };

            function dibujar(tiempo) {
                // Conserva cuadros intermedios incluso si se retrasa un refresco.
                transcurrido += Math.max(0, Math.min(tiempo - tiempoAnterior, duracionDeslizamiento / 3));
                tiempoAnterior = tiempo;
                const proporcion = Math.min(1, transcurrido / duracionDeslizamiento);
                avanceLateral = proporcion ** 2 * (3 - 2 * proporcion);
                ventana.style.setProperty('--avance-lateral', avanceLateral);
                alCambiarAltura?.();

                if (proporcion < 1) fotograma = requestAnimationFrame(dibujar);
                else terminarDeslizamiento();
            }

            fotograma = requestAnimationFrame(dibujar);
        });
    }

    function mostrar(indice, deslizar = false) {
        if (!fotos.length) return;
        terminarDeslizamiento?.();
        if (visible === indice) return;

        const indiceAnterior = visible;
        fotos[indice].hidden = false;
        visible = indice;
        actualizarIndicadores(visible);

        if (deslizar) return deslizarFotos(indiceAnterior);
        fotos[indiceAnterior].hidden = true;
        alCambiarAltura?.();
    }

    function programarSiguiente(siguiente, sesionActual, espera = intervalo) {
        if (fotos.length < 2) return;

        const carga = preparar(siguiente);
        rotacion = setTimeout(async () => {
            const cargada = await carga;
            if (sesion !== sesionActual) return;
            const inicio = performance.now();
            if (cargada) await mostrar(siguiente, true);
            if (sesion === sesionActual) {
                const restante = Math.max(0, intervalo - (performance.now() - inicio));
                programarSiguiente((siguiente + 1) % fotos.length, sesionActual, restante);
            }
        }, espera);
    }

    function iniciar() {
        if (!fotos.length) return;
        preparar(0);
        mostrar(0);
        actualizarIndicadores(0);
        programarSiguiente(1 % fotos.length, ++sesion);
    }

    function reanudar() {
        if (fotos.length < 2) return;
        clearTimeout(rotacion);
        programarSiguiente((visible + 1) % fotos.length, ++sesion);
    }

    function pausar() {
        clearTimeout(rotacion);
        sesion++;
        terminarDeslizamiento?.();
    }

    return {
        fotos,
        alturaInterpolada,
        preparar,
        mostrar,
        iniciar,
        reanudar,
        pausar,
        get visible() {
            return visible;
        },
    };
}

function conectarCortina({seccion, barra, panelDesplegable, contenido, onMedir, onFijar, onCerrar}) {
    let avanceCortina = 0;
    let destinoCortina = 0;
    let fotogramaCortina = null;
    let esperaHover = null;

    function cancelarEsperaHover() {
        clearTimeout(esperaHover);
        esperaHover = null;
    }

    function abierto() {
        return barra.getAttribute('aria-expanded') === 'true';
    }

    function moverCortina(destino, terminar, alProgresar) {
        if (fotogramaCortina !== null) {
            cancelAnimationFrame(fotogramaCortina);
            fotogramaCortina = null;
        }
        destinoCortina = destino;
        const origen = avanceCortina;
        if (origen === destino) {
            terminar();
            return;
        }
        const inicio = performance.now();

        function dibujar(tiempo) {
            const proporcion = Math.min(1, Math.max(0, (tiempo - inicio) / duracionCortina));
            const avance = proporcion ** 3 * (4 - 3 * proporcion);
            avanceCortina = origen + (destino - origen) * avance;
            panelDesplegable.style.setProperty('--avance-cortina', avanceCortina);
            onMedir(avanceCortina);
            alProgresar?.(avanceCortina);

            if (proporcion < 1) {
                fotogramaCortina = requestAnimationFrame(dibujar);
            } else {
                fotogramaCortina = null;
                terminar();
            }
        }

        fotogramaCortina = requestAnimationFrame(dibujar);
    }

    function fijar() {
        barra.setAttribute('aria-expanded', 'true');
        panelDesplegable.setAttribute('aria-hidden', 'false');
        if (contenido.contains(document.activeElement)) barra.focus();
        contenido.inert = true;
        onFijar?.();
    }

    function desplegar(inmediato = false) {
        cancelarEsperaHover();
        if (destinoCortina === 1 && !inmediato) return;
        onMedir(avanceCortina);
        panelDesplegable.dataset.desplegado = '';
        if (inmediato) {
            if (fotogramaCortina !== null) {
                cancelAnimationFrame(fotogramaCortina);
                fotogramaCortina = null;
            }
            destinoCortina = 1;
            avanceCortina = 1;
            panelDesplegable.style.setProperty('--avance-cortina', 1);
            fijar();
            return;
        }
        moverCortina(1, fijar);
    }

    function cerrar() {
        cancelarEsperaHover();
        if (destinoCortina === 0) return;
        const estabaAbierto = abierto();
        const topSeccionInicial = seccion.getBoundingClientRect().top;
        const scrollInicial = window.scrollY;
        const encabezado = document.querySelector('.site-header');
        const altoEncabezado = encabezado && getComputedStyle(encabezado).position === 'sticky'
            ? encabezado.getBoundingClientRect().height
            : 0;
        const seguirArriba = estabaAbierto && topSeccionInicial < altoEncabezado + 16;
        const scrollDestino = seguirArriba
            ? Math.max(0, scrollInicial + topSeccionInicial - altoEncabezado - 16)
            : null;

        barra.setAttribute('aria-expanded', 'false');
        panelDesplegable.setAttribute('aria-hidden', 'true');
        contenido.inert = false;
        onCerrar?.(false);
        moverCortina(
            0,
            () => {
                delete panelDesplegable.dataset.desplegado;
                onMedir(0);
                onCerrar?.(true);
                if (scrollDestino !== null) {
                    window.scrollTo({ top: scrollDestino, behavior: 'instant' });
                }
            },
            avance => {
                if (scrollDestino !== null) {
                    window.scrollTo({
                        top: scrollDestino + (scrollInicial - scrollDestino) * avance,
                        behavior: 'instant',
                    });
                }
            },
        );
    }

    barra.addEventListener('pointerenter', evento => {
        if (evento.pointerType === 'touch' || destinoCortina === 1) return;
        cancelarEsperaHover();
        esperaHover = setTimeout(() => {
            esperaHover = null;
            desplegar();
        }, retardoHoverCortina);
    });
    barra.addEventListener('pointerleave', evento => {
        if (evento.pointerType === 'touch') return;
        cancelarEsperaHover();
    });
    barra.addEventListener('click', () => {
        cancelarEsperaHover();
        if (destinoCortina === 1) cerrar();
        else desplegar();
    });
    barra.addEventListener('keydown', evento => {
        if (evento.key === 'Escape') cerrar();
    });

    return {
        abierto,
        desplegar,
        cerrar,
        get avance() {
            return avanceCortina;
        },
    };
}

for (const seccion of document.querySelectorAll('[data-carrusel-seccion]')) {
    const barra = seccion.querySelector('[data-carrusel-barra]');
    const visor = seccion.querySelector('[data-carrusel-visor]');
    if (!visor) continue;

    const contenido = seccion.querySelector('[data-carrusel-contenido]');
    const ventana = visor.querySelector('.carrusel-seccion__ventana');
    let anchoSeccion = 0;
    let alturaContenido = 0;
    let alturaDisponible = 0;
    let cortina;

    const deslizador = crearDeslizadorImagenes(ventana, () => ajustarAlturas(cortina?.avance ?? 0));

    function ajustarAlturas(avanceCortina = 0) {
        const alturaVentana = deslizador.alturaInterpolada(anchoSeccion, alturaDisponible);
        visor.style.setProperty('--altura-ventana', `${alturaVentana}px`);

        // El contenido conserva su altura natural abajo mientras no está abierto.
        if (avanceCortina === 0 || (avanceCortina >= 1 && seccion.classList.contains('carrusel-seccion--abierta'))) {
            seccion.style.removeProperty('--altura-desplegable');
            seccion.style.removeProperty('--altura-contenido');
        } else {
            seccion.style.setProperty('--altura-desplegable', `${alturaVentana * avanceCortina}px`);
            seccion.style.setProperty('--altura-contenido', `${alturaContenido * (1 - avanceCortina)}px`);
        }
    }

    function medirSeccion(avanceCortina = cortina?.avance ?? 0) {
        const medidasBarra = barra.getBoundingClientRect();
        anchoSeccion = medidasBarra.width;
        if (avanceCortina === 0 && !seccion.classList.contains('carrusel-seccion--abierta')) {
            alturaContenido = contenido.getBoundingClientRect().height;
        }
        alturaDisponible = Math.max(1, window.innerHeight - 2 * medidasBarra.height);
        ajustarAlturas(avanceCortina);
    }

    cortina = conectarCortina({
        seccion,
        barra,
        panelDesplegable: visor,
        contenido,
        onMedir: avance => {
            if (avance === 0) medirSeccion(0);
            else ajustarAlturas(avance);
        },
        onFijar: () => {
            seccion.classList.add('carrusel-seccion--abierta');
            seccion.style.removeProperty('--altura-desplegable');
            seccion.style.removeProperty('--altura-contenido');
            deslizador.reanudar();
        },
        onCerrar: terminado => {
            deslizador.pausar();
            if (!terminado) {
                seccion.classList.remove('carrusel-seccion--abierta');
                alturaContenido = contenido.getBoundingClientRect().height;
                ajustarAlturas(cortina.avance);
                if (cortina.avance === 0) {
                    deslizador.preparar(0);
                    deslizador.mostrar(0);
                }
            } else {
                seccion.style.removeProperty('--altura-desplegable');
                seccion.style.removeProperty('--altura-contenido');
                deslizador.preparar(0);
                deslizador.mostrar(0);
            }
        },
    });

    const abrirOriginal = cortina.desplegar;
    cortina.desplegar = (inmediato = false) => {
        if (cortina.avance === 0) {
            deslizador.preparar(0);
            deslizador.mostrar(0);
        }
        abrirOriginal(inmediato);
    };

    window.addEventListener('resize', () => medirSeccion());
    if (window.ResizeObserver) {
        new ResizeObserver(() => {
            if (cortina.avance === 0 || cortina.abierto()) medirSeccion();
        }).observe(contenido);
    }
    document.addEventListener('visibilitychange', () => {
        if (document.hidden) {
            if (!cortina.abierto()) cortina.cerrar();
            else deslizador.pausar();
        } else if (cortina.abierto()) {
            deslizador.reanudar();
        }
    });
}

function conectarConmutadorCatalogo(catalogo, estaAbierto) {
    const boton = catalogo.querySelector('[data-alternar-catalogo]');
    const pista = catalogo.querySelector('[data-catalogo-pista]');
    const panelServicios = catalogo.querySelector('[data-panel-catalogo="servicios"]');
    const panelEquipos = catalogo.querySelector('[data-panel-catalogo="equipos"]');
    const cabeceraServicios = catalogo.querySelector('[data-cabecera-panel="servicios"]');
    const cabeceraEquipos = catalogo.querySelector('[data-cabecera-panel="equipos"]');
    const etiqueta = boton?.querySelector('[data-etiqueta-cambio]');
    if (!boton || !pista || !panelServicios || !panelEquipos || !cabeceraServicios || !cabeceraEquipos || !etiqueta) {
        return null;
    }

    const reducirMovimiento = window.matchMedia('(prefers-reduced-motion: reduce)');
    let panelActivo = 'servicios';
    let fotogramaPanel = null;
    let limpiarTransicion = null;

    function actualizarControles(nombre) {
        const esEquipos = nombre === 'equipos';
        cabeceraServicios.hidden = esEquipos;
        cabeceraEquipos.hidden = !esEquipos;
        boton.setAttribute('aria-pressed', esEquipos ? 'true' : 'false');
        boton.dataset.lado = esEquipos ? 'servicios' : 'equipos';
        etiqueta.textContent = esEquipos ? 'Servicios' : 'Equipos';
    }

    function detenerTransicion() {
        if (fotogramaPanel !== null) {
            cancelAnimationFrame(fotogramaPanel);
            fotogramaPanel = null;
        }
        limpiarTransicion?.();
    }

    function mostrar(destino, inmediato = false) {
        const nombre = destino === 'equipos' ? 'equipos' : 'servicios';
        detenerTransicion();

        const salida = nombre === 'equipos' ? panelServicios : panelEquipos;
        const entrada = nombre === 'equipos' ? panelEquipos : panelServicios;
        const sinCambios = nombre === panelActivo && !entrada.hidden && salida.hidden;
        panelActivo = nombre;
        actualizarControles(nombre);
        if (sinCambios) return;

        if (inmediato || reducirMovimiento.matches || !estaAbierto()) {
            salida.hidden = true;
            entrada.hidden = false;
            return;
        }

        const alturaOrigen = pista.getBoundingClientRect().height;
        entrada.hidden = false;
        const alturaDestino = entrada.getBoundingClientRect().height;
        pista.style.height = `${alturaOrigen}px`;
        pista.dataset.direccion = nombre === 'equipos' ? 'adelante' : 'atras';
        salida.dataset.deslizamientoPanel = 'salida';
        entrada.dataset.deslizamientoPanel = 'entrada';
        pista.style.setProperty('--avance-panel', 0);

        const duracionPanel = 420;
        const inicio = performance.now();
        limpiarTransicion = () => {
            salida.hidden = true;
            delete salida.dataset.deslizamientoPanel;
            delete entrada.dataset.deslizamientoPanel;
            delete pista.dataset.direccion;
            pista.style.removeProperty('--avance-panel');
            pista.style.removeProperty('height');
            limpiarTransicion = null;
        };

        function animar(tiempo) {
            const proporcion = Math.min(1, Math.max(0, (tiempo - inicio) / duracionPanel));
            const avance = 1 - (1 - proporcion) ** 3;
            pista.style.setProperty('--avance-panel', avance);
            pista.style.height = `${alturaOrigen + (alturaDestino - alturaOrigen) * avance}px`;

            if (proporcion < 1) {
                fotogramaPanel = requestAnimationFrame(animar);
            } else {
                fotogramaPanel = null;
                limpiarTransicion?.();
            }
        }

        fotogramaPanel = requestAnimationFrame(animar);
    }

    boton.addEventListener('click', () => {
        mostrar(panelActivo === 'servicios' ? 'equipos' : 'servicios');
    });

    return {
        mostrar,
        restablecer: () => mostrar('servicios', true),
    };
}

for (const seccion of document.querySelectorAll('[data-catalogo-seccion]')) {
    const barra = seccion.querySelector('[data-carrusel-barra]');
    const catalogo = seccion.querySelector('[data-catalogo-desplegable]');
    const hoja = catalogo?.querySelector('[data-catalogo-hoja]') || catalogo;
    const contenido = seccion.querySelector('[data-carrusel-contenido]');
    if (!barra || !catalogo || !hoja || !contenido) continue;

    const compacto = seccion.querySelector('[data-carrusel-compacto]');
    const ventanaCompacta = compacto?.querySelector('.carrusel-compacto__ventana');
    const deslizadorCompacto = ventanaCompacta ? crearDeslizadorImagenes(ventanaCompacta) : null;
    deslizadorCompacto?.iniciar();

    let alturaContenido = 0;
    let alturaCatalogo = 0;
    let cortina;
    const conmutador = conectarConmutadorCatalogo(catalogo, () => Boolean(cortina?.abierto()));

    function medir(avance = 0) {
        if (avance >= 1 && catalogo.hasAttribute('data-abierto')) {
            seccion.style.removeProperty('--altura-desplegable');
            seccion.style.removeProperty('--altura-contenido');
            return;
        }
        if (avance === 0) {
            seccion.style.removeProperty('--altura-desplegable');
            seccion.style.removeProperty('--altura-contenido');
            alturaContenido = contenido.getBoundingClientRect().height;
            alturaCatalogo = hoja.getBoundingClientRect().height;
            return;
        }
        seccion.style.setProperty('--altura-desplegable', `${alturaCatalogo * avance}px`);
        seccion.style.setProperty('--altura-contenido', `${alturaContenido * (1 - avance)}px`);
    }

    cortina = conectarCortina({
        seccion,
        barra,
        panelDesplegable: catalogo,
        contenido,
        onMedir: avance => {
            if (avance === 0) {
                alturaContenido = contenido.getBoundingClientRect().height;
                alturaCatalogo = hoja.getBoundingClientRect().height;
            }
            medir(avance);
        },
        onFijar: () => {
            catalogo.dataset.abierto = '';
            seccion.classList.add('carrusel-seccion--abierta');
            seccion.style.removeProperty('--altura-desplegable');
            seccion.style.removeProperty('--altura-contenido');
            deslizadorCompacto?.pausar();
        },
        onCerrar: terminado => {
            if (!terminado) {
                alturaCatalogo = hoja.getBoundingClientRect().height;
                delete catalogo.dataset.abierto;
                seccion.classList.remove('carrusel-seccion--abierta');
                alturaContenido = contenido.getBoundingClientRect().height;
                medir(cortina.avance);
            } else {
                seccion.style.removeProperty('--altura-desplegable');
                seccion.style.removeProperty('--altura-contenido');
                conmutador?.restablecer();
                deslizadorCompacto?.reanudar();
            }
        },
    });

    seccion.addEventListener('sacmin:abrir-catalogo', evento => {
        const panelDestino = evento?.detail?.panel === 'equipos' ? 'equipos' : 'servicios';
        conmutador?.mostrar(panelDestino, true);
        if (!cortina.abierto()) cortina.desplegar(true);
    });

    window.addEventListener('resize', () => medir(cortina.avance));
    if (window.ResizeObserver) {
        const observador = new ResizeObserver(() => {
            if (cortina.abierto()) {
                seccion.style.removeProperty('--altura-desplegable');
                seccion.style.removeProperty('--altura-contenido');
            } else {
                medir(cortina.avance);
            }
        });
        observador.observe(contenido);
        observador.observe(hoja);
    }
    document.addEventListener('visibilitychange', () => {
        if (document.hidden) {
            if (!cortina.abierto()) cortina.cerrar();
            deslizadorCompacto?.pausar();
        } else if (!cortina.abierto()) {
            deslizadorCompacto?.reanudar();
        }
    });
}
