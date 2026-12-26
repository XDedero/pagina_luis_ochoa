const duracionCortina = 900;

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

    function abierto() {
        return barra.getAttribute('aria-expanded') === 'true';
    }

    function moverCortina(destino, terminar) {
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
        if (destinoCortina === 0) return;
        barra.setAttribute('aria-expanded', 'false');
        panelDesplegable.setAttribute('aria-hidden', 'true');
        contenido.inert = false;
        onCerrar?.(false);
        moverCortina(0, () => {
            delete panelDesplegable.dataset.desplegado;
            onMedir(0);
            onCerrar?.(true);
        });
    }

    barra.addEventListener('click', () => {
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

        // El contenido conserva su altura natural aunque la fila del carrusel cambie.
        if (avanceCortina === 0) {
            seccion.style.removeProperty('--altura-seccion');
        } else {
            const alturaFila = alturaContenido + (alturaVentana - alturaContenido) * avanceCortina;
            seccion.style.setProperty('--altura-seccion', `${alturaFila}px`);
        }
    }

    function medirSeccion(avanceCortina = cortina?.avance ?? 0) {
        const medidasBarra = barra.getBoundingClientRect();
        anchoSeccion = medidasBarra.width;
        alturaContenido = contenido.getBoundingClientRect().height;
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
        onFijar: () => deslizador.reanudar(),
        onCerrar: terminado => {
            deslizador.pausar();
            if (!terminado && cortina.avance === 0) {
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
    const botones = [...catalogo.querySelectorAll('[data-alternar-catalogo]')];
    const conmutador = catalogo.querySelector('[data-catalogo-conmutador]');
    const escenario = catalogo.querySelector('.catalogo-escenario');
    const pista = catalogo.querySelector('[data-catalogo-pista]');
    const panelServicios = catalogo.querySelector('[data-panel-catalogo="servicios"]');
    const panelEquipos = catalogo.querySelector('[data-panel-catalogo="equipos"]');
    const cabeceraServicios = catalogo.querySelector('[data-cabecera-panel="servicios"]');
    const cabeceraEquipos = catalogo.querySelector('[data-cabecera-panel="equipos"]');
    if (!botones.length || !pista || !panelServicios || !panelEquipos || !cabeceraServicios || !cabeceraEquipos) {
        return null;
    }

    const curvaDeslizamiento = 'cubic-bezier(0.25, 0.8, 0.25, 1)';
    const duracionDeslizamiento = 620;
    const duracionCabecera = 520;
    let panelActivo = 'servicios';
    let animacionesActivas = [];
    let limpiarTransicion = null;
    let alturaFlechasBase = 0;

    function medirAlturaOculta(elemento) {
        const estabaOculto = elemento.hidden;
        if (!estabaOculto) {
            return elemento.getBoundingClientRect().height;
        }
        const posicionPrevia = elemento.style.position;
        const visibilidadPrevia = elemento.style.visibility;
        const anchoPrevio = elemento.style.width;
        const pointerPrevio = elemento.style.pointerEvents;
        elemento.style.position = 'absolute';
        elemento.style.visibility = 'hidden';
        elemento.style.width = '100%';
        elemento.style.pointerEvents = 'none';
        elemento.hidden = false;
        const altura = elemento.getBoundingClientRect().height;
        elemento.hidden = true;
        elemento.style.position = posicionPrevia;
        elemento.style.visibility = visibilidadPrevia;
        elemento.style.width = anchoPrevio;
        elemento.style.pointerEvents = pointerPrevio;
        return altura;
    }

    function sincronizarGeometria() {
        if (!estaAbierto()) return;
        if (conmutador) {
            conmutador.style.removeProperty('min-height');
            const altoServicios = medirAlturaOculta(cabeceraServicios);
            const altoEquipos = medirAlturaOculta(cabeceraEquipos);
            const altoMinimo = Math.ceil(Math.max(altoServicios, altoEquipos));
            if (altoMinimo > 0) {
                conmutador.style.minHeight = `${altoMinimo}px`;
            }
        }
        if (escenario) {
            if (!panelServicios.hidden) {
                const alturaActual = panelServicios.getBoundingClientRect().height;
                if (alturaActual > 0) alturaFlechasBase = alturaActual;
            } else if (!alturaFlechasBase) {
                const alturaReferencia = pista.getBoundingClientRect().height;
                if (alturaReferencia > 0) alturaFlechasBase = alturaReferencia;
            }
            if (alturaFlechasBase > 0) {
                escenario.style.setProperty('--centro-flechas', `${Math.round(alturaFlechasBase / 2)}px`);
            }
        }
    }

    sincronizarGeometria();
    window.addEventListener('resize', () => {
        if (!limpiarTransicion) sincronizarGeometria();
    });

    function animarCabecera(nombre, sentido, inmediato) {
        const esEquipos = nombre === 'equipos';
        const activa = esEquipos ? cabeceraEquipos : cabeceraServicios;
        const puedeAnimar = !inmediato && estaAbierto() && conmutador && typeof activa.animate === 'function';

        cabeceraServicios.hidden = esEquipos;
        cabeceraEquipos.hidden = !esEquipos;
        for (const boton of botones) {
            boton.setAttribute('aria-pressed', esEquipos ? 'true' : 'false');
        }

        if (!puedeAnimar) return;

        const desplazamiento = sentido === 'atras' ? '-44px' : '44px';
        animacionesActivas.push(
            activa.animate(
                [
                    { opacity: 0, transform: `translate3d(${desplazamiento}, 0, 0)` },
                    { opacity: 1, transform: 'translate3d(0, 0, 0)' },
                ],
                { duration: duracionCabecera, easing: curvaDeslizamiento },
            ),
        );
    }

    function detenerTransicion() {
        const pendientes = animacionesActivas;
        animacionesActivas = [];
        for (const animacion of pendientes) {
            animacion.cancel();
        }
        limpiarTransicion?.();
    }

    function mostrar(destino, inmediato = false, direccion = null) {
        const nombre = destino === 'equipos' ? 'equipos' : 'servicios';
        detenerTransicion();

        const salida = nombre === 'equipos' ? panelServicios : panelEquipos;
        const entrada = nombre === 'equipos' ? panelEquipos : panelServicios;
        const sinCambios = nombre === panelActivo && !entrada.hidden && salida.hidden;
        const sentido = direccion === 'atras' || direccion === 'adelante'
            ? direccion
            : (nombre === 'equipos' ? 'adelante' : 'atras');
        panelActivo = nombre;

        if (sinCambios) {
            animarCabecera(nombre, sentido, true);
            return;
        }

        const puedeAnimar = !inmediato && estaAbierto() && typeof entrada.animate === 'function';
        if (!puedeAnimar) {
            animarCabecera(nombre, sentido, true);
            salida.hidden = true;
            entrada.hidden = false;
            sincronizarGeometria();
            return;
        }

        sincronizarGeometria();
        const alturaOrigen = pista.getBoundingClientRect().height;
        salida.dataset.deslizamientoPanel = 'salida';
        entrada.dataset.deslizamientoPanel = 'entrada';
        entrada.hidden = false;
        const alturaDestino = entrada.getBoundingClientRect().height;

        pista.style.height = `${Math.max(alturaOrigen, alturaDestino)}px`;
        pista.dataset.direccion = sentido;

        animarCabecera(nombre, sentido, false);

        const limpieza = () => {
            if (limpiarTransicion !== limpieza) return;
            limpiarTransicion = null;
            salida.hidden = true;
            delete salida.dataset.deslizamientoPanel;
            delete entrada.dataset.deslizamientoPanel;
            delete pista.dataset.direccion;
            pista.style.removeProperty('height');
            const pendientes = animacionesActivas;
            animacionesActivas = [];
            for (const animacion of pendientes) {
                animacion.cancel();
            }
            sincronizarGeometria();
        };
        limpiarTransicion = limpieza;

        const inicioEntrada = sentido === 'atras' ? '-104%' : '104%';
        const finSalida = sentido === 'atras' ? '104%' : '-104%';
        const animSalida = salida.animate(
            [
                { transform: 'translate3d(0, 0, 0)' },
                { transform: `translate3d(${finSalida}, 0, 0)` },
            ],
            { duration: duracionDeslizamiento, easing: curvaDeslizamiento, fill: 'forwards' },
        );
        const animEntrada = entrada.animate(
            [
                { transform: `translate3d(${inicioEntrada}, 0, 0)` },
                { transform: 'translate3d(0, 0, 0)' },
            ],
            { duration: duracionDeslizamiento, easing: curvaDeslizamiento, fill: 'forwards' },
        );
        animacionesActivas.push(animSalida, animEntrada);

        animEntrada.finished.then(
            () => limpieza(),
            () => {},
        );
    }

    for (const boton of botones) {
        boton.addEventListener('click', () => {
            const direccion = boton.dataset.alternarCatalogo === 'atras' ? 'atras' : 'adelante';
            mostrar(panelActivo === 'servicios' ? 'equipos' : 'servicios', false, direccion);
        });
    }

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
            seccion.style.removeProperty('--altura-seccion');
            return;
        }
        if (avance === 0) {
            seccion.style.removeProperty('--altura-seccion');
            alturaContenido = contenido.getBoundingClientRect().height;
            alturaCatalogo = hoja.getBoundingClientRect().height;
            return;
        }
        const alturaFila = alturaContenido + (alturaCatalogo - alturaContenido) * avance;
        seccion.style.setProperty('--altura-seccion', `${alturaFila}px`);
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
            seccion.style.removeProperty('--altura-seccion');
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
                seccion.style.removeProperty('--altura-seccion');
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
            if (cortina.abierto()) seccion.style.removeProperty('--altura-seccion');
            else medir(cortina.avance);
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

for (const seccion of document.querySelectorAll('[data-conmutador-seccion]')) {
    const conmutador = conectarConmutadorCatalogo(seccion, () => true);
    seccion.addEventListener('sacmin:abrir-catalogo', evento => {
        const panelDestino = evento?.detail?.panel === 'equipos' ? 'equipos' : 'servicios';
        conmutador?.mostrar(panelDestino);
    });
}

for (const compacto of document.querySelectorAll('[data-carrusel-compacto]')) {
    if (compacto.closest('[data-catalogo-seccion]')) continue;
    const ventana = compacto.querySelector('.carrusel-compacto__ventana');
    if (!ventana) continue;
    const deslizador = crearDeslizadorImagenes(ventana);
    deslizador.iniciar();
    document.addEventListener('visibilitychange', () => {
        if (document.hidden) deslizador.pausar();
        else deslizador.reanudar();
    });
}
