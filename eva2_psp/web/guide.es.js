'use strict';
// The guide of guide.js in Spanish. start.js loads it in place of that one for who plays in Spanish (words.js). The same
// topics and lessons in the same order, with the names of the Spanish program. What the game shows as a picture is still
// English there: such words stand in capitals, as on the screen, with their Spanish beside them.
{
  const scenarios = 'Escenarios';
  topic(scenarios, 'Cómo se abren los escenarios',
    'Los escenarios del 1 al 4, el 19 y el 20 están abiertos desde el principio. Los otros catorce se abren mientras juegas.',
    'Los escenarios del 5 al 17 se abren gracias a las relaciones. Presiona Triángulo ([V]) o [Esc], elige “Relaciones” y compara los dos gráficos. Los dos puntos deben tener al menos un 70% de interés, es decir, quedar a unos cuatro cuadros de ALTO o más cerca.',
    'La simpatía también tiene que coincidir: los dos puntos con el 70% o más, o los dos con el 30% o menos. Si uno siente cariño y el otro rechazo, no se abre nada.',
    'El escenario se abre y se guarda solo en cuanto lo logras, aunque estés en medio de otro. Un mensaje te dice cuál es. Sigue abierto aunque después se distancien o cargues una partida anterior.',
    'El escenario 18 se abre cuando ya están abiertos todos los anteriores, del 1 al 17.');
  topic(scenarios, 'Quién abre cada escenario',
    'Funciona con cualquier protagonista. Con Toji y Hikari es al revés: cada uno abre la historia del otro.',
    {columns: ['Acércate a', 'Se abre'], rows: [
      ['Misato', '5. Batalla de mujeres'],
      ['Gendo', '6. Proyecto de Complementación Humana'],
      ['Fuyutsuki', '7. Ensueño sin fin'],
      ['Ritsuko', '8. La mujer es fuego'],
      ['Maya', '9. Años verdes'],
      ['Hyuga', '10. Cielo incierto'],
      ['Aoba', '11. Cielo de cobalto'],
      ['Kaji', '12. Contra SEELE'],
      ['Hikari', '13. Con todo el corazón'],
      ['Kensuke', '14. Al despertar del sueño'],
      ['Toji', '15. Quien vio la primavera'],
      ['Kaworu', '16. Ala rota'],
      ['Pen Pen', '17. Aún no tocado por manos humanas']]},
    'Dos se abren enseguida: Shinji y Kaworu ya son cercanos cuando empieza el escenario 1, igual que Rei y Gendo al empezar el 3.');
  topic(scenarios, 'Los veinte escenarios',
    {columns: ['Escenario', 'Juegas con', 'De qué trata'], rows: [
      ['1. Ataque de un Ángel', 'Shinji', 'La historia original, con tutorial. Ideal para la primera partida.'],
      ['2. Pero amo este mundo', 'Shinji', 'Ama a todos antes de que te amen, y el mundo cambiará.'],
      ['3. Rei, más allá del corazón', 'Rei', 'Quién era antes de ser Rei y para qué existe su alma.'],
      ['4. Un beso donde más duele', 'Asuka', 'Asuka lucha y esconde lo frágil que es.'],
      ['5. Batalla de mujeres', 'Misato', 'Busca la verdad sobre la muerte de su padre.'],
      ['6. Proyecto de Complementación Humana', 'Gendo', 'Espera el día en que pueda unir todos los corazones en uno.'],
      ['7. Ensueño sin fin', 'Fuyutsuki', 'Sigue el rastro de un amor que perdió.'],
      ['8. La mujer es fuego', 'Ritsuko', 'Una mujer utilizada se vuelve contra los hombres que la usaron.'],
      ['9. Años verdes', 'Maya', 'Mantiene el mundo a distancia y espera encontrar la paz.'],
      ['10. Cielo incierto', 'Hyuga', 'Va tras la verdad para poder ver a Misato.'],
      ['11. Cielo de cobalto', 'Aoba', 'Dejó la música por NERV. ¿Hizo lo correcto?'],
      ['12. Contra SEELE', 'Kaji', 'Solo contra SEELE y NERV, en busca de la verdad.'],
      ['13. Con todo el corazón', 'Toji', 'Lo da todo por su hermana, que está en el hospital.'],
      ['14. Al despertar del sueño', 'Kensuke', 'Sueña con pilotar un Eva y luego descubre lo que eso significa.'],
      ['15. Quien vio la primavera', 'Hikari', 'No logra ser sincera sobre lo que siente por Toji.'],
      ['16. Ala rota', 'Kaworu', 'Nació como Ángel. ¿Adónde irá su alma?'],
      ['17. Aún no tocado por manos humanas', 'Pen Pen', 'Participa en sorteos y junta sellos de cupones.'],
      ['18. Shibamuratic Balance', 'Shinji', 'El modo más difícil. Gana con todo en contra.'],
      ['19. Otro mundo', 'Shinji', 'Un mundo sin Ángeles. Viene del juego de PS2.'],
      ['20. Toji, otra vez', 'Toji', 'Después del último Ángel. Viene del juego de PS2.']]});
  topic(scenarios, 'Terminar un escenario',
    'Los escenarios se dividen en episodios. Cada uno te lleva de la vida diaria a un combate contra un Ángel y, al terminar, el juego te ofrece guardar.',
    'Los eventos de la historia empiezan solos a medida que avanzas. El último lleva al final y a los créditos.',
    'Los escenarios 19 y 20 tienen introducción, pero después no hay eventos fijos de la historia. Disfruta de los días libres en Tokio-3.');
  topic(scenarios, 'Modo observador',
    'MODO OBSERVADOR aparece en el menú del título cuando abres tu primer escenario nuevo. Elige a quién observar. Aquí no controlas a nadie.');
  topic(scenarios, 'Info secreta',
    'Presiona Triángulo ([V]) o [Esc] y elige “Info secreta”. Reúne 24 temas, desde la estructura del Eva hasta el Geofront. Cada uno tiene cuatro niveles: Info pública, Info general, Info reservada y Alto secreto.',
    'Averigua más para ver los niveles superiores. Busca acciones como “Sonsacar secretos” e “Indagar secretos a dúo”, y usa los documentos secretos cuando consigas alguno. Las páginas nuevas llevan la marca NUEVO.');
  topic(scenarios, 'Qué se guarda',
    'Tu partida se guarda en un espacio cuando eliges “Guardar datos” en el mapa de Tokio-3 o en el de NERV, o cuando aceptas guardar al final de un episodio. En el escenario de Pen Pen solo puedes guardar al terminar un combate.',
    'Los escenarios abiertos se guardan solos, aparte de esos espacios. Eso no guarda la partida que estás jugando.',
    'Todo queda en este navegador. “Exportar partidas”, en los ajustes ([M]), te da una copia en un archivo ZIP.');

  const basics = 'Primeros pasos';
  topic(basics, 'Cómo usar esta guía',
    '“Paso a paso” muestra qué hay en el juego, cómo se juega y cómo abrir más contenido. En “Referencia”, busca una palabra como Impulso o elige un tema de la lista.',
    'Si es tu primera vez, elige el escenario 1. Cuenta la historia de Shinji y te enseña a jugar sobre la marcha.');
  topic(basics, 'Avanzar en la historia',
    'Si en el escenario 1 la historia no avanza, visita otro lugar o deja pasar el tiempo. Algunos eventos solo empiezan en cierto lugar o a cierta hora.',
    'A partir del escenario 2, casi nunca hace falta cumplir encargos para avanzar. Hasta que llegue el próximo Ángel, aprovecha el tiempo como quieras.');
  topic(basics, 'Elegir un objetivo',
    'Si juegas con un piloto, reparte tu tiempo entre la vida en Tokio-3 y la lucha contra los Ángeles. Los demás personajes pueden apoyar a los pilotos y a NERV desde la sombra.',
    'Primero sigue los eventos del escenario que elegiste. En otra partida puedes dedicarte a tu personaje favorito o simplemente ver qué pasa en la ciudad.');

  const daily = 'Vida diaria';
  topic(daily, 'Un día en Tokio-3',
    'Entre combates, los estudiantes van a la escuela y el personal de NERV va a trabajar. Puedes actuar hasta la hora de dormir de tu personaje. Entonces termina el día y duermes hasta la mañana siguiente.',
    'Este ciclo sigue hasta que aparece un Ángel. Aprovecha los días para entrenar, cultivar relaciones, subir el AT y acumular Impulso.');
  topic(daily, 'AT e Impulso',
    'Fíjate en los dos valores de la parte inferior de la pantalla. El AT mide cuánto se abre tu personaje a los demás. Si es alto, tiene el corazón abierto. Si es bajo, se encierra en sí mismo.',
    'El Impulso mide las ganas de actuar, y las acciones importantes lo gastan. Tendrás más libertad con el AT alto y mucho Impulso acumulado.');
  topic(daily, 'Subir el AT',
    'Las experiencias agradables dejan buenos recuerdos y suben el AT. Las dolorosas dejan malos recuerdos y lo bajan. El balance entre unos y otros determina tu AT base.',
    'El buen estado físico aumenta ese valor y el malo lo reduce. Busca experiencias agradables y atiende tus necesidades. La IA Anno también puede cambiar el AT.');
  topic(daily, 'Acumular Impulso',
    'Las experiencias difíciles te dan Impulso. Ganas más cuando el AT es bajo y muy poco cuando es alto.',
    'Gastar Impulso aumenta su máximo: cuanto más gastas, más puede subir cuando tu personaje despierta a la mañana siguiente. Un día con el AT bajo es un buen momento para ganarlo y gastarlo.');
  topic(daily, 'Acciones disponibles',
    'Presiona Círculo ([Enter]) o [Right click] para ver qué puedes hacer. Puedes tratar con alguien, usar algo del lugar donde estás o hacer algo por tu cuenta.',
    'Junto a cada acción ves el AT que exige y el Impulso que cuesta. Si una acción está en gris, quizá necesites un AT más alto o más bajo. La hora, el lugar, las emociones y las relaciones también cambian las opciones.');
  topic(daily, 'Relaciones',
    'Presiona Triángulo ([V]) o [Esc] y abre “Relaciones”. El eje horizontal es el INTERÉS y el vertical, la SIMPATÍA. En el gráfico de la otra persona el interés va al revés, así que ALTO siempre queda hacia el centro de la pantalla.',
    'Los puntos del gráfico registran cómo cambia la relación con cada interacción.',
    'El óvalo translúcido vuelve poco a poco a ser un círculo y arrastra los cambios recientes hacia sus valores anteriores. Acercarse a alguien lleva tiempo: hay que tratarse muchas veces.',
    'Si dejas de hablar con alguien, su interés se apaga poco a poco y la simpatía vuelve a un punto neutro.',
    'Acercarte a la gente también abre escenarios nuevos. Mira “Quién abre cada escenario”.');
  topic(daily, 'El tiempo y el sueño',
    'En la vida diaria el tiempo no se detiene. Los estudiantes pueden asistir a clase si llegan a la escuela entre las 8 a.m. y las 3 p.m. También puedes entrenar, trabajar en NERV, encontrarte con gente o buscar objetos.',
    'Si ya terminaste por hoy, puedes acostarte temprano. La hora de dormir depende del personaje, pero suele rondar la 1 de la madrugada. Tu personaje despierta seis horas después de acostarse.');
  topic(daily, 'Qué hacen los demás',
    'Todos los demás actúan por su cuenta. Cada personaje tiene 16 deseos que compiten entre sí, desde beber algo hasta hacer su trabajo. La fuerza de cada uno depende del estado físico, la hora, el lugar, la compañía y las circunstancias.',
    'El deseo más fuerte decide la siguiente acción. Un personaje con sed puede ir hasta una máquina expendedora y comprar un jugo.');
  topic(daily, 'Recuerdos',
    'Los personajes recuerdan lo que hacen y lo que les pasa. Los buenos recuerdos suben el AT y los dolorosos lo bajan.',
    'Unos y otros se desvanecen con el tiempo. Cuando una experiencia pierde influencia, el AT vuelve poco a poco a su valor anterior, aunque no hagas nada.',
    'A veces los personajes hablan de sus recuerdos. Pregúntales qué ha pasado últimamente para enterarte de lo que te perdiste.');
  topic(daily, 'Emociones',
    'Los personajes pueden sentir 27 emociones. Lo que haces y cómo te trata la gente puede cambiar tu ánimo. Puedes verlo después de una conversación, junto al cambio de la relación, o en “Estado”, en el menú del sistema.',
    'Algunas emociones habilitan acciones y otras las impiden. El ánimo también influye en lo que quieren hacer los demás. Si alguien está enojado, dale tiempo para calmarse antes de volver a intentarlo.');
  topic(daily, 'Estado físico',
    'Abre “Estado” para ver el hambre, la sed, el sueño, las ganas de ir al baño y el aseo. Cambian a lo largo del día. Come, bebe, descansa, ve al baño y báñate para mantenerte en buen estado.',
    'Un buen estado ayuda a mantener alto el AT. Si lo necesitas bajo para alguna acción, puedes descuidar tus necesidades.',
    'Los demás también tienen necesidades. Si le hablas a alguien que tiene hambre o que necesita ir al baño, puedes causarle mala impresión.');
  topic(daily, 'Habilidades y entrenamiento',
    'Todos pueden entrenar oficina, información y combate cuerpo a cuerpo. Según tu papel, también puedes tener habilidades de sincronización, estrategia, desarrollo, operación o espionaje. Mira tus niveles en “Estado”.',
    'En los pilotos, el combate cuerpo a cuerpo hace que los efectos de apoyo duren más. Una mejor sincronización puede aumentar la velocidad, acortar el tiempo de carga y acelerar la recuperación del Hayflick.',
    'Una habilidad alta facilita algunos pulsos, pero los de su propio entrenamiento se vuelven más difíciles a medida que mejoras.');
  topic(daily, 'Pulsos',
    'Un pulso es un reto de reflejos. Aparece en entrenamientos, clases, combates y algunos eventos. Mira las tres barras que se mueven. Presiona el botón que corresponde cuando la punta de una barra toque la zona de acierto: Triángulo ([V]) para la barra de arriba, Círculo ([Enter]) para la del medio y Cruz ([B]) para la de abajo. También puedes hacer clic en la barra.',
    'Tienes hasta diez intentos. Un botón equivocado, una barra que dejas pasar o una pulsación fuera de la zona terminan la secuencia al instante.',
    'En un pulso de efecto cuenta cada acierto y la velocidad aumenta más. Un pulso de resultado exige los diez aciertos. Un AT alto y los factores favorables ensanchan la zona de acierto. Los desfavorables la estrechan.');
  topic(daily, 'Daños en la ciudad',
    'Los daños en Tokio-3 afectan la vida diaria. La tienda puede tener menos productos y tus compañeros de clase pueden ser evacuados.',
    'Si la ciudad queda inhabitable, todos los civiles la abandonan y la vida diaria se limita al cuartel general de NERV. En los combates, reduce los daños para no perder la ciudad.');
  topic(daily, 'IA Anno',
    'La IA Anno ajusta el siguiente periodo de vida diaria según lo que hiciste antes y cómo combatiste. Tiene en cuenta tus acciones, los lugares donde pasaste el tiempo y tu AT.',
    'Puede alterar las relaciones al empezar un día, influir en las emociones o hacer caer de golpe el AT. Si cumples ciertas condiciones en combate, puede subirte el AT.',
    'La IA Anno no actúa en el escenario 1.');
  topic(daily, 'DEFCON',
    'DEFCON viene de “Defense Condition”, el estado de alerta. Míralo junto al reloj, arriba a la izquierda. El nivel 5 indica normalidad. Con el tiempo el número baja hacia 1, lo que avisa de que un Ángel está por aparecer.',
    'Algunos eventos pueden provocar un ataque sin importar el nivel de alerta. El escenario 1 usa los eventos de la historia en lugar del indicador DEFCON.');

  const prep = 'Preparación';
  topic(prep, 'Preparar a un piloto',
    'Entrena combate cuerpo a cuerpo y sincronización antes de que aparezca el próximo Ángel. Mantén alto el AT y guarda Impulso suficiente para los comandos de combate.',
    'Si tienes tiempo, ayuda a los demás pilotos a subir también su AT.');
  topic(prep, 'Dinero de bolsillo y sueldos',
    'Una vez al mes, al empezar un periodo de vida diaria, los estudiantes reciben dinero de bolsillo y los adultos, su sueldo. Shinji y Asuka tienen que pedírselo a Misato.',
    'También puedes pedir dinero a otros personajes. La cantidad depende de la persona, así que elige a alguien que pueda ayudarte.');
  topic(prep, 'Conseguir objetos',
    'Compra en la tienda, pídele un objeto a alguien o propón un intercambio. Otros personajes también pueden hacerte regalos.',
    'Algunos objetos puedes hacerlos tú. Por ejemplo, si preparas un almuerzo, tendrás comida para llevar.');
  topic(prep, 'Prueba de armónicos',
    'Si juegas con un piloto, ve a una instalación de NERV y pide a Ritsuko o a Maya una prueba de armónicos. Si acepta, empezará un pulso de efecto.',
    'Tu AT puede subir o bajar según tu precisión.');
  topic(prep, 'Entrenamiento de sincronización',
    'En una instalación de NERV, pide a Ritsuko o a Maya un entrenamiento de sincronización. Si acepta, empezará un pulso de efecto.',
    'El resultado decide cuánto sube tu sincronización. La prueba de armónicos, en cambio, afecta el AT.');

  const combat = 'Combate';
  topic(combat, 'Ganar y perder',
    'Reduce a cero la resistencia del Ángel para destruirlo. Pierdes si la resistencia de tu Eva llega a cero o si el Ángel destruye el cuartel general de NERV.',
    'El Ángel se dirige al Área Cero de Tokio-3. Si la atraviesa, cruza el Geofront hacia el cuartel general. Detenlo antes de que llegue ahí.',
    'Los daños en las defensas de la ciudad hacen más difíciles los próximos combates, aunque ganes. Protege al Eva y a Tokio-3 siempre que puedas.');
  topic(combat, 'Dónde aparecen los Ángeles',
    'Cuando el DEFCON llega a 1, un Ángel aparece en Tokio-3. Antes del combate, el círculo del mapa muestra la zona donde se espera su llegada. Los Evas se despliegan según ese cálculo.',
    'La posición inicial exacta se revela al empezar el combate. Entonces el Ángel avanza hacia el Área Cero. En el escenario 1, los eventos de la historia deciden cuándo aparece.');
  topic(combat, 'Cable umbilical y energía',
    'Los edificios de energía alimentan a tu Eva por un cable umbilical. No te alejes más de lo que alcanza el cable, o conéctate a otro edificio para llegar más lejos.',
    'Si cortas el cable, el Eva pasa a su energía de reserva. Cuando se agota, no puedes moverte ni dar órdenes. Vuelve a conectarte antes de que se acabe el tiempo.');
  topic(combat, 'Seguir a un Ángel',
    'Un Ángel en movimiento interfiere con los sensores. Su posición exacta solo se ve cuando entra en el alcance de detección de una defensa de la ciudad o cuando otro Eva puede verlo.',
    'Si lo pierdes, usa la ruta prevista desde su última posición conocida para salirle al paso. Cuantas más defensas queden en pie, más fácil será seguirlo.');
  topic(combat, 'Atacar en el mapa',
    'El abanico translúcido que rodea a tu Eva muestra el alcance de ataque. Algunas armas agregan otra zona delante del Eva. Gira hacia el Ángel y, cuando entre en el alcance, presiona Círculo ([Enter]) o [Right click] y elige un ataque.',
    'La posición cambia tus opciones. Contra un enemigo de frente puedes dar una estocada con el cuchillo progresivo. Contra uno a tu lado puedes usar una patada media.',
    'El Ángel también puede atacar cuando tu Eva entra en su alcance.');
  topic(combat, 'Tácticas de combate',
    '“Ponerse en guardia” o “Apuntar” pueden mejorar el efecto de tu siguiente acción. Los comandos de apoyo gastan Impulso, así que mira el indicador antes de decidirte.',
    'Rodea al Ángel con varios Evas para neutralizar mejor su Campo A.T. Observa a los otros pilotos y encadena los golpes antes de que se recupere el Hayflick del Ángel.');

  const contents = 'Qué hay en el juego';
  lesson(contents, 'Veinte escenarios', 'scenarios', 'La lista de escenarios con el 06, Proyecto de Complementación Humana, resaltado junto a Gendo Ikari.',
    [42, 42, 'Cada escenario cuenta una historia distinta, con su propio protagonista. Del 1 al 4, el 19 y el 20 están abiertos desde el principio. Otros catorce se abren mientras juegas.'],
    [44.5, 88, 'Las notas cuentan de qué trata la historia. Empieza por el 01, que sigue la historia original y te enseña a jugar.']);
  lesson(contents, 'Días y combates', 'days', 'Shinji en su habitación a las 8:12 a.m. Cinco barras junto al reloj muestran DEFCON 5.',
    [23, 4, 'Las barras junto al reloj son el DEFCON. Bajan de 5 a 1, y entonces ataca un Ángel. Después del combate sigue la vida diaria.'],
    [50, 95, 'Usa los días para prepararte. Un AT alto y mucho Impulso te ayudan en el próximo combate, igual que las habilidades entrenadas.']);
  lesson(contents, 'Una ciudad llena de gente', 'town', 'El mapa de Tokio-3 con la secundaria elegida. Ahí están Hikari, Toji y Kensuke.',
    [91, 50.5, 'Sal por la puerta principal para elegir adónde ir. Los lugares con el nombre apagado están cerrados.'],
    [41, 78, 'PRESENTES muestra quién está ahí en este momento. Cada quien tiene su propia vida y va de un lugar a otro durante el día.'],
    [8.5, 18, 'Los rótulos encendidos indican lo que hay en el lugar. Esta escuela tiene baño (WC) y algo de beber (BEBE).']);
  lesson(contents, 'Secretos por descubrir', 'secret', 'La pantalla “Info secreta” con Estructura del Eva, Eva Unidad 01, Segunda Elegida y Yui Ikari, cada tema marcado como nuevo.',
    [33, 54, 'Presiona [Esc] y elige “Info secreta” para leer lo que sabes de 24 temas, como la Unidad 01, SEELE y el Geofront.'],
    [78, 54, 'Cada tema tiene cuatro niveles, de Info pública a Alto secreto. Para ver más, pregunta a la gente por los secretos y usa los documentos que consigas.']);

  const first = 'Primer escenario';
  lesson(first, 'Empezar a jugar', 'main', 'El menú de la PSP con ELEGIR ESCENARIO resaltado sobre CARGAR DATOS.',
    [30, 25, 'Después de la introducción, haz clic en el título o presiona [Enter]. Luego haz clic en ELEGIR ESCENARIO, o elígelo con [↑] [↓] y [Enter].'],
    [37, 47, '¿Ya tienes una partida? Elige CARGAR DATOS para continuarla.']);
  lesson(first, 'Elegir a Shinji', 'pilot', 'Shinji Ikari con el escenario 01, Ataque de un Ángel, resaltado en azul.',
    [38, 42, 'Haz clic en el 01, ATAQUE DE UN ÁNGEL, para seguir a Shinji en su primer combate.'],
    [41, 84, 'Aquí puedes leer las notas del escenario. Si te equivocaste de menú, presiona [Right click] o [Esc] para volver.']);
  lesson(first, 'Seguir la historia', 'story', 'Shinji habla mientras aparece el Ángel. Al final del cuadro de texto hay una flecha pequeña.',
    [16, 78, 'El nombre de la izquierda te dice quién habla. En combate, sigue las instrucciones de Misato.'],
    [85, 94, 'Cuando aparezca la flecha pequeña, haz clic o presiona [Enter] para ver la siguiente frase. Mantén presionado [Ctrl] para saltar el texto. En el juego, [Enter] es ○ y [Esc] es ✕.']);

  const fight = 'Primer combate';
  lesson(fight, 'Mover la Unidad 01', 'move', 'La Unidad 01 es la marca azul 01. El mapa de la ciudad está a la derecha.',
    [42, 70, 'Haz clic en el suelo para caminar hasta ahí, o mantén presionado el botón para cambiar de dirección. En el teclado, [W] avanza y [A] [D] giran. La vista gira con tu Eva.'],
    [73, 37, 'Usa el mapa para interceptar al Ángel antes de que llegue al Área Cero. La distancia está arriba a la izquierda.']);
  lesson(fight, 'Cuidar la energía', 'power', 'El menú de comandos con “Ver el mapa completo” y “Cortar cable umbilical”.',
    [42, 50, 'Presiona [Right click] o [Enter] para abrir los comandos. “Ver el mapa completo” te deja examinar unidades y edificios. Lo mismo hace un clic en el mapa pequeño.'],
    [46, 60, 'Por ahora, deja el cable conectado. Si lo cortas, empieza la cuenta atrás de la energía de reserva. Vuelve a conectarte en un edificio ENE antes de que se agote.']);
  lesson(fight, 'Revisar tus ataques', 'list', 'La lista ATAQUES con “Golpe de canto” elegido y su alcance, potencia y tiempo de carga.',
    [37, 19, 'En el mapa completo, examina la Unidad 01 y abre “Ataques”. Usa [↑] [↓] o la rueda del mouse para comparar los ataques.'],
    [77, 49, 'Mira aquí la dirección y el tiempo de carga. Los dos botones dicen “Volver” porque esta lista solo muestra datos. Vuelve atrás con [Esc] o [Right click] hasta que se cierre el mapa.']);
  lesson(fight, 'Atacar al Ángel', 'attack', 'La Unidad 01 en el mapa de combate, con la resistencia del Ángel arriba.',
    [41, 35, 'Gira hacia la marca roja del Ángel. Cuando entre en el abanico translúcido que rodea a la Unidad 01, presiona [Right click] o [Enter] y elige un ataque.'],
    [37, 11, 'La barra RESIST. de arriba es la resistencia del Ángel. La de abajo es la tuya. Si no aparece ningún ataque, cierra el menú con [Esc] y acércate más.']);

  lesson(daily, 'Explorar Tokio-3', 'room', 'Shinji junto a su cama. El reloj está arriba a la izquierda y “Sentarse en la cama” aparece abajo a la derecha.',
    [51, 49, 'Haz clic en el piso para caminar hasta ahí, o usa [W] [A] [S] [D]. Mantén presionado [Shift] para caminar despacio. Prueba con la cama de Shinji.'],
    [68, 84, 'Espera a que aparezca un aviso. Haz clic en él o presiona [Enter] para ver las acciones, y luego haz clic en una. Con [Esc] o [Right click] sales.']);
  lesson(daily, 'Planear el día', 'action', 'Son las 8 a.m. Los indicadores de abajo muestran 42 de AT y 90 de Impulso.',
    [8, 15, 'Mira el reloj. Los estudiantes pueden asistir a clase entre las 8 a.m. y las 3 p.m. También puedes entrenar, trabajar en NERV o encontrarte con gente.'],
    [25, 87, 'El AT influye en las acciones que puedes elegir. Los buenos momentos lo suben. Guarda algo de Impulso para las acciones de combate.']);
  lesson(daily, 'Ver lo que cuesta una acción', 'impulse', '“Desquitarse con la pared” exige un AT de 45 o menos y cuesta 30 de Impulso. Shinji tiene 42 de AT y 90 de Impulso.',
    [72, 46, 'La flecha hacia abajo significa que el AT debe ser de 45 o menos. Además, esta acción cuesta 30 de Impulso.'],
    [40, 87, 'Compara con los indicadores de abajo. Con 42 de AT y 90 de Impulso, Shinji puede hacerlo y le quedarán 60 de Impulso.']);
  lesson(daily, 'Ver cómo está Shinji', 'status', 'La pantalla “Estado” de Shinji muestra su estado físico, cinco necesidades y sus habilidades.',
    [37.5, 56.5, 'Presiona [Esc] y elige “Estado”. Si el AT está bajo, revisa estas cinco necesidades. Come, bebe o descansa según haga falta.'],
    [67.8, 40, 'Entrena “Lucha” y “Sincro” antes del próximo combate. En NERV, pide a Ritsuko o a Maya un entrenamiento de sincronización.']);
  lesson(daily, 'Encontrar a alguien', 'locate', 'Shinji llama a NERV para encontrar a Asuka. Le contestan que está en “Casa Katsuragi”.',
    [42, 16, 'Presiona [Right click], elige “Localizar por teléfono” y luego un nombre. Haz clic para avanzar en la llamada.'],
    [35, 74, 'Ve adonde te diga NERV. La gente cambia de lugar con el paso del tiempo: si no encuentras a quien buscas, vuelve a preguntar.']);
  lesson(daily, 'Empezar una conversación', 'talk', 'Shinji habla con Pen Pen. “Mostrar interés” cuesta 12 de Impulso.',
    [42, 51, 'Haz clic en alguien para acercarte, o camina hasta ahí y presiona [Enter]. Luego haz clic en un tema.'],
    [89, 46, 'Mira cuánto Impulso cuesta antes de decidirte. Si una opción está apagada, prueba otro tema o vuelve más tarde.']);

  const progress = 'Cómo avanzar';
  lesson(progress, 'Hacer avanzar la historia', 'episode', 'La ventana “Cargar partida” muestra una partida del episodio 1, día 1, de “Pero amo este mundo”.',
    [60, 44, 'Los escenarios se dividen en episodios. Cada uno va de la vida diaria a un combate contra un Ángel y, al terminar, el juego te ofrece guardar.'],
    [22.8, 47.5, 'Si en el escenario 1 no ocurre nada, visita otro lugar o deja pasar el tiempo. A partir del escenario 2 casi no hay encargos: vive el día a día, gana los combates y la historia avanzará sola.']);
  lesson(progress, 'Ver las relaciones', 'graph', 'Dos gráficos muestran los sentimientos de Shinji a la izquierda y los de Asuka a la derecha.',
    [31, 56, 'Presiona [Esc], elige “Relaciones” y luego a dos personas. Cuanto más arriba está un punto, más simpatía siente esa persona por la otra.'],
    [69, 61, 'En los dos gráficos, el interés aumenta hacia el centro de la pantalla. Habla a menudo con la gente para mantenerlo.']);
  lesson(progress, 'Abrir un escenario nuevo', 'close', 'Los gráficos de Shinji y Misato. Los dos puntos están cerca del borde de arriba y hacia el centro de la pantalla.',
    [38.5, 41, 'Elige a alguien cuya historia quieras jugar. Lleva tu punto a unos cuatro cuadros de ALTO o más cerca, tanto en INTERÉS como en SIMPATÍA.'],
    [63.5, 43, 'Su punto también tiene que llegar ahí. Si los dos no se soportan, también sirve: interés en ALTO y simpatía en BAJO en los dos gráficos.']);
  lesson(progress, 'Se abre solo', 'unlock', 'Un mensaje sobre el juego dice que está abierto el escenario 5, Batalla de mujeres.',
    [32, 9, 'El escenario se abre en cuanto llegan a esa cercanía, y se guarda solo. No hace falta terminar el que estás jugando.'],
    [94, 9, 'En este ejemplo fue Misato. Para saber quién abre cada escenario, elige “Referencia” arriba y mira en “Escenarios”.']);
  lesson(progress, 'Jugar lo que abriste', 'watch', 'El menú del título con ELEGIR ESCENARIO, CARGAR DATOS, OPCIONES y MODO OBSERVADOR.',
    [31, 15, 'Guarda tu partida, luego presiona [Esc] y elige “Volver al título”. Tu nuevo escenario está en ELEGIR ESCENARIO.'],
    [37, 77, 'MODO OBSERVADOR aparece con tu primer escenario nuevo. Elige ahí a quién quieres observar.']);
  lesson(progress, 'Guardar la partida', 'saveop', 'El comando “Guardar datos” está apagado mientras Shinji está en su habitación.',
    [53, 51, '“Guardar datos” está apagado aquí. En el mapa de Tokio-3 o en el de NERV, presiona [Esc] y elige “Guardar datos”.'],
    [94, 41, 'Antes de volver al título, haz clic en un espacio o elige uno con [↑] [↓]. En la ventana de guardado, [Enter] acepta y [Esc] cancela.']);

  forFingers.push(
    ['Presiona Triángulo ([V]) o [Esc]', 'Toca △'],
    ['Presiona Círculo ([Enter]) o [Right click] para ver', 'Toca ○ para ver'],
    ['presiona Círculo ([Enter]) o [Right click] y elige', 'toca ○ y elige'],
    ['Presiona el botón que corresponde cuando la punta de una barra toque la zona de acierto: Triángulo ([V]) para la barra de arriba, Círculo ([Enter]) para la del medio y Cruz ([B]) para la de abajo. También puedes hacer clic en la barra.', 'Toca una barra cuando su punta llegue a la zona de acierto. Puedes tocarla en cualquier parte.'],
    ['Un botón equivocado, una barra que dejas pasar o una pulsación', 'Una barra equivocada, una que dejas pasar o un toque'],
    ['en los ajustes ([M]), te da', 'en los ajustes, te da'],
    ['Después de la introducción, haz clic en el título o presiona [Enter]. Luego haz clic en ELEGIR ESCENARIO, o elígelo con [↑] [↓] y [Enter].', 'Después de la introducción, toca el título. Luego toca ELEGIR ESCENARIO.'],
    ['Haz clic en el 01, ATAQUE DE UN ÁNGEL', 'Toca el 01, ATAQUE DE UN ÁNGEL'],
    ['presiona [Right click] o [Esc] para volver', 'toca ✕ para volver'],
    ['Cuando aparezca la flecha pequeña, haz clic o presiona [Enter] para ver la siguiente frase. Mantén presionado [Ctrl] para saltar el texto. En el juego, [Enter] es ○ y [Esc] es ✕.', 'Cuando aparezca la flecha pequeña, toca en cualquier parte para ver la siguiente frase. Mantén presionado Saltar para pasar rápido el texto.'],
    ['Haz clic en el suelo para caminar hasta ahí, o mantén presionado el botón para cambiar de dirección. En el teclado, [W] avanza y [A] [D] giran. La vista gira con tu Eva.', 'Toca el suelo para caminar hasta ahí, o usa la palanca: arriba avanza, izquierda y derecha giran. La vista gira con tu Eva.'],
    ['Presiona [Right click] o [Enter] para abrir los comandos. “Ver el mapa completo” te deja examinar unidades y edificios. Lo mismo hace un clic en el mapa pequeño.', 'Toca ○ para abrir los comandos. “Ver el mapa completo” te deja examinar unidades y edificios. Lo mismo pasa si tocas el mapa pequeño.'],
    ['Usa [↑] [↓] o la rueda del mouse para comparar los ataques.', 'Arrastra por la lista para comparar los ataques.'],
    ['Vuelve atrás con [Esc] o [Right click] hasta', 'Vuelve atrás con ✕ hasta'],
    ['presiona [Right click] o [Enter] y elige', 'toca ○ y elige'],
    ['cierra el menú con [Esc]', 'cierra el menú con ✕'],
    ['Haz clic en el piso para caminar hasta ahí, o usa [W] [A] [S] [D]. Mantén presionado [Shift] para caminar despacio.', 'Toca el piso para caminar hasta ahí, o usa la palanca. Muévela solo un poco para caminar despacio.'],
    ['Haz clic en él o presiona [Enter] para ver las acciones, y luego haz clic en una. Con [Esc] o [Right click] sales.', 'Toca ○ para ver las acciones y luego toca una. Con ✕ sales.'],
    ['Presiona [Right click], elige “Localizar por teléfono” y luego un nombre. Haz clic para avanzar en la llamada.', 'Toca ○, elige “Localizar por teléfono” y luego un nombre. Toca la pantalla para avanzar en la llamada.'],
    ['Haz clic en alguien para acercarte, o camina hasta ahí y presiona [Enter]. Luego haz clic en un tema.', 'Toca a alguien para acercarte, o camina hasta ahí y toca ○. Luego toca un tema.'],
    ['haz clic en un espacio o elige uno con [↑] [↓]. En la ventana de guardado, [Enter] acepta y [Esc] cancela.', 'toca un espacio y vuelve a tocarlo para guardar ahí.'],
    ['Presiona [Esc] y', 'Toca △ y'], ['Presiona [Esc],', 'Toca △,'], ['presiona [Esc] y', 'toca △ y']
  );
}
